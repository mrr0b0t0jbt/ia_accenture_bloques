"""Genera docs/api.md ejecutando cada ejemplo contra la aplicacion.

Uso:
    python generar_api_md.py              # escribe docs/api.md
    python generar_api_md.py --comprobar  # falla si no esta al dia
Se ejecuta desde la raiz del repositorio. Los ejemplos corren en memoria
sobre el indice y el modelo simulados (sin red ni claves): la respuesta
de cada uno es la que el servicio devuelve en esa configuracion.
"""

import contextlib
import json
import os
import sys
from pathlib import Path

from ejecutar_matriz import abrir_cliente
from ejemplos_api import EJEMPLOS
from servicio import logica
from servicio.main import app
from servicio.simulacion import IndiceSimulado, ModeloSimulado

SALIDA = Path("docs/api.md")
BASE = "http://127.0.0.1:8000"
CORRECTA = "Respuesta correcta."
# Variables que cambian la respuesta de /salud: se fijan vacias al generar,
# para que el documento no dependa del .env ni de las claves de quien lo
# genera. Vacia cuenta como "sin clave" y "desarrollo".
ENTORNO_FIJO = {"CLAUDE_API_KEY": "", "GEMINI_API_KEY": "", "ENTORNO": ""}


class ModeloQueFalla:
    """Modelo que lanza una excepcion: produce el error interno (500)."""

    def invoke(self, mensajes):
        raise RuntimeError("modelo caido")


@contextlib.contextmanager
def con_entorno(entorno):
    """Fija variables de entorno y las restaura al salir."""
    antes = {nombre: os.environ.get(nombre) for nombre in entorno}
    os.environ.update(entorno)
    try:
        yield
    finally:
        for nombre, valor in antes.items():
            if valor is None:
                os.environ.pop(nombre, None)
            else:
                os.environ[nombre] = valor


def celda(texto):
    """Texto seguro para una celda de tabla Markdown."""
    return str(texto).replace("|", "\\|").replace("\n", " ")


def regla(esquema):
    """Resume las restricciones de un campo en una frase corta."""
    partes = []
    if "minLength" in esquema and "maxLength" in esquema:
        minimo, maximo = esquema["minLength"], esquema["maxLength"]
        partes.append(f"{minimo} a {maximo} caracteres")
    if "pattern" in esquema:
        partes.append(f"formato `{esquema['pattern']}`")
    return ", ".join(partes) or "sin restriccion"


def esquema_de(spec, ref):
    return spec["components"]["schemas"][ref.rsplit("/", 1)[1]]


def curl(ej):
    orden = f"curl -s {BASE}{ej['ruta']}"
    if "json" in ej:
        cuerpo = json.dumps(ej["json"], ensure_ascii=False)
        cuerpo = cuerpo.replace("'", "'\\''")
        orden = (
            f"curl -s -X {ej['metodo']} {BASE}{ej['ruta']} \\\n"
            '  -H "Content-Type: application/json" \\\n'
            f"  -d '{cuerpo}'"
        )
    return orden


def ejecutar(cliente, ej):
    """Ejecuta un ejemplo y devuelve (estado, cuerpo JSON)."""
    falla = ej.get("modelo") == "falla"
    if falla:
        logica.configurar(IndiceSimulado(), ModeloQueFalla(), k=3)
    try:
        r = cliente.request(ej["metodo"], ej["ruta"], json=ej.get("json"))
    finally:
        if falla:
            logica.configurar(IndiceSimulado(), ModeloSimulado(), k=3)
    return r.status_code, r.json()


def seccion_ejemplo(cliente, ej):
    estado, cuerpo = ejecutar(cliente, ej)
    texto = json.dumps(cuerpo, ensure_ascii=False, indent=2)
    nota = [ej["nota"], ""] if ej.get("nota") else []
    return [
        f"#### {ej['id']}. {ej['titulo']}",
        "",
        *nota,
        "```",
        curl(ej),
        "```",
        "",
        f"Respuesta: estado **{estado}**.",
        "",
        "```json",
        texto,
        "```",
        "",
    ]


def tabla_de_campos(spec, ref, titulo, con_regla):
    """Tabla de los campos de un esquema: nombre, (regla) y descripcion."""
    campos = esquema_de(spec, ref)["properties"]
    if con_regla:
        lineas = [titulo, "", "| Campo | Regla | Descripcion |"]
        lineas.append("|-------|-------|-------------|")
    else:
        lineas = [titulo, "", "| Campo | Descripcion |"]
        lineas.append("|-------|-------------|")
    for nombre, e in campos.items():
        if con_regla:
            lineas.append(
                f"| `{nombre}` | {celda(regla(e))} | "
                f"{celda(e['description'])} |"
            )
        else:
            lineas.append(f"| `{nombre}` | {celda(e['description'])} |")
    return lineas + [""]


def seccion_operacion(cliente, spec, metodo, ruta, op):
    lineas = [f"## {metodo.upper()} {ruta}", "", op["summary"] + ".", ""]
    if op.get("description"):
        lineas += [op["description"], ""]
    if "requestBody" in op:
        ref = op["requestBody"]["content"]["application/json"]
        lineas += tabla_de_campos(
            spec, ref["schema"]["$ref"], "**Cuerpo (JSON)**", True
        )
    ok = op["responses"].get("200", {}).get("content", {})
    if "application/json" in ok:
        ref = ok["application/json"]["schema"]["$ref"]
        lineas += tabla_de_campos(
            spec, ref, "**Campos de la respuesta (200)**", False
        )
    lineas += ["**Respuestas**", "", "| Estado | Significado |"]
    lineas.append("|--------|-------------|")
    for codigo, r in op["responses"].items():
        texto = CORRECTA if codigo == "200" else r["description"]
        lineas.append(f"| {codigo} | {celda(texto)} |")
    lineas += ["", "**Ejemplos**", ""]
    for ej in EJEMPLOS:
        if ej["metodo"] == metodo.upper() and ej["ruta"] == ruta:
            lineas += seccion_ejemplo(cliente, ej)
    return lineas


def seccion_errores(spec):
    lineas = [
        "## Formato de los errores",
        "",
        "Todos los errores tienen la misma forma:",
        "",
    ]
    ref = "#/components/schemas/ErrorRespuesta"
    lineas += tabla_de_campos(spec, ref, "**Campos del error**", False)
    return lineas


def operaciones(spec):
    """Pares (METODO, ruta) que el contrato declara."""
    return {
        (metodo.upper(), ruta)
        for ruta, metodos in spec["paths"].items()
        for metodo in metodos
    }


def sin_ejemplos(spec):
    """Operaciones del servicio que ningun ejemplo ilustra."""
    cubiertas = {(ej["metodo"], ej["ruta"]) for ej in EJEMPLOS}
    return sorted(
        f"{metodo} {ruta}"
        for metodo, ruta in operaciones(spec) - cubiertas
    )


def ejemplos_huerfanos(spec):
    """Ejemplos cuya operacion el contrato no declara."""
    declaradas = operaciones(spec)
    return [
        ej["id"] for ej in EJEMPLOS
        if (ej["metodo"], ej["ruta"]) not in declaradas
    ]


def documento():
    with con_entorno(ENTORNO_FIJO):
        return _documento()


def _documento():
    cliente = abrir_cliente()
    spec = app.openapi()
    lineas = [
        "# Referencia de la API",
        "",
        "Generado por `generar_api_md.py`: cada respuesta es la que "
        "el servicio devuelve con el indice y el modelo simulados y sin "
        "claves. No se edita a mano.",
        "",
        f"Direccion base: {BASE}",
        "",
    ]
    for ruta, metodos in spec["paths"].items():
        for metodo, op in metodos.items():
            lineas += seccion_operacion(cliente, spec, metodo, ruta, op)
    lineas += seccion_errores(spec)
    return "\n".join(lineas)


def main(argumentos):
    if any(a != "--comprobar" for a in argumentos):
        print("uso: python generar_api_md.py [--comprobar]")
        return 2
    spec = app.openapi()
    huerfanos = ejemplos_huerfanos(spec)
    if huerfanos:
        print("ejemplos sin operacion: " + ", ".join(huerfanos))
        return 1
    faltan = sin_ejemplos(spec)
    if faltan:
        print("sin ejemplos: " + ", ".join(faltan))
        return 1
    texto = documento()
    if "--comprobar" in argumentos:
        try:
            actual = SALIDA.read_text(encoding="utf-8")
        except OSError:
            actual = None
        if actual != texto:
            print(f"{SALIDA} esta desactualizado: "
                  "ejecuta python generar_api_md.py")
            return 1
        print(f"{SALIDA} esta al dia con el servicio")
        return 0
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(texto, encoding="utf-8")
    print(f"escrito {SALIDA}: {len(EJEMPLOS)} ejemplos ejecutados")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
