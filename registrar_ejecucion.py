"""Genera docs/registro_ejecucion.md con la evidencia de una corrida (Bloque 41).

Uso (con la composicion levantada; con compose.simulado.yaml no hacen falta claves):

    COMPOSE_FILE=compose.yaml:compose.simulado.yaml docker compose up -d --build --wait
    python registrar_ejecucion.py

Escribe solo la zona automatica (entre AUTO:INICIO y AUTO:FIN). Lo que se escriba fuera de esa zona se conserva.
El modo de cada pieza (real o simulado) no lo declara el script a mano: lo deduce de como esta corriendo el contenedor
de la API (su comando y sus montajes), que es un hecho que la maquina puede medir.
"""
import datetime
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

import httpx2

import ejecutar_escenarios as ee
from buscar_secretos import ASIGNACION, CLAVE_GOOGLE

REGISTRO = Path("docs/registro_ejecucion.md")
BITACORA = Path("docs/bitacora_ajustes.md")
INICIO = "<!-- AUTO:INICIO -->"
FIN = "<!-- AUTO:FIN -->"
MARCA_SIMULADO = "servicio.simulado"

# Piezas cuyo modo no cambia: la API y la interfaz siempre corren en contenedor.
COMPONENTES_FIJOS = [
    ("Interfaz web", "real", "contenedor asistente-vulnerabilidades/interfaz"),
    ("API", "real", "contenedor asistente-vulnerabilidades/api"),
]

PARTE_MANUAL = """## Qué se observó

[COMPLETAR] Lo que viste al ejecutar y que las cifras no dicen.

## Qué no se probó

[COMPLETAR] Lo que esta ejecución no demuestra, en una o dos frases.

## Siguiente paso

[COMPLETAR] Una sola acción concreta para la próxima iteración.
"""


def comando(*args):
    r = subprocess.run(args, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def commit_del_codigo():
    codigo, hash_corto = comando("git", "rev-parse", "--short", "HEAD")
    if codigo != 0:
        return "sin repositorio git"
    _, cambios = comando("git", "status", "--porcelain", "--", ".", f":!{REGISTRO}")
    estado = "con cambios sin confirmar" if cambios else "sin cambios"
    return f"{hash_corto} ({estado})"


def servicios():
    """Estado de Compose por servicio. Acepta una lista JSON o un objeto por linea (varia segun la version)."""
    codigo, texto = comando("docker", "compose", "ps", "--format", "json")
    if codigo != 0 or not texto:
        return []
    try:
        datos = json.loads(texto)
        return datos if isinstance(datos, list) else [datos]
    except ValueError:
        return [json.loads(ln) for ln in texto.splitlines() if ln.startswith("{")]


def imagenes(filas):
    return ", ".join(f"{f['Image']} ({f.get('Health') or f.get('State')})" for f in filas)


def comando_de_la_api():
    """Comando completo del contenedor de la API (el campo Command de 'compose ps' viene truncado en Podman)."""
    codigo, id_ = comando("docker", "compose", "ps", "-q", "api")
    if codigo != 0 or not id_:
        return None
    codigo, texto = comando("docker", "inspect", "--format", "{{json .Config.Cmd}}", id_.splitlines()[0])
    if codigo != 0:
        return None
    try:
        return " ".join(json.loads(texto) or [])
    except (ValueError, TypeError):
        return None


def modo_de_la_api(arranque):
    """Deduce el modo: 'simulado' si la API arranca servicio.simulado; 'real' si no; 'desconocido' sin contenedor."""
    if arranque is None:
        return "desconocido"
    return "simulado" if MARCA_SIMULADO in arranque else "real"


def componentes_variables(modo):
    if modo == "simulado":
        return [
            ("Recuperación", "simulado", "IndiceSimulado (servicio/simulacion.py), sin índice ni embeddings"),
            ("Modelo", "simulado", "ModeloSimulado (servicio/simulacion.py), sin red ni clave"),
        ]
    if modo == "real":
        return [
            ("Recuperación", "real", "índice Chroma del contenedor (vectorstore)"),
            ("Modelo", "real", "Claude, con la clave del entorno"),
        ]
    return [
        ("Recuperación", "desconocido", "no se pudo leer el contenedor de la API"),
        ("Modelo", "desconocido", "no se pudo leer el contenedor de la API"),
    ]


def pruebas():
    """Devuelve (pasan, fallan, omitidas) de la suite completa."""
    _, texto = comando(sys.executable, "-m", "pytest", "-q")
    cifras = []
    for palabra in ("passed", "failed", "skipped"):
        m = re.search(rf"(\d+) {palabra}", texto)
        cifras.append(int(m.group(1)) if m else 0)
    return tuple(cifras)


def iteraciones():
    if not BITACORA.exists():
        return 0, 0
    filas = [
        ln
        for ln in BITACORA.read_text(encoding="utf-8").splitlines()
        if ln.startswith("| ") and ln[2:3].isdigit()
    ]
    conservadas = sum(1 for ln in filas if "| conservar |" in ln)
    return len(filas), conservadas


def zona_automatica():
    resultados = ee.correr("interfaz")
    cumplidos = sum(1 for r in resultados if not r["motivos"])
    pasan, fallan, omitidas = pruebas()
    hechas, conservadas = iteraciones()
    filas_compose = servicios()
    modo = modo_de_la_api(comando_de_la_api())
    ahora = datetime.datetime.now(datetime.timezone.utc)
    lineas = [
        "## Ejecución",
        "",
        "| Campo | Valor |",
        "|---|---|",
        f"| Fecha (UTC) | {ahora:%Y-%m-%d %H:%M:%S} |",
        f"| Commit del código | {commit_del_codigo()} |",
        f"| Python | {platform.python_version()} |",
        f"| Imágenes | {imagenes(filas_compose)} |",
        "",
        "## Componentes",
        "",
        "| Componente | Modo | Detalle |",
        "|---|---|---|",
    ]
    lineas += [f"| {c} | {m} | {d} |" for c, m, d in COMPONENTES_FIJOS + componentes_variables(modo)]
    lineas += [
        "",
        "## Resultados",
        "",
        f"- Escenarios: {cumplidos} de {len(resultados)} cumplidos (por la interfaz).",
        f"- Pruebas automáticas: {pasan} pasan, {fallan} fallan, {omitidas} omitidas.",
        f"- Ajustes: {hechas} iteraciones, {conservadas} conservadas (ver docs/bitacora_ajustes.md).",
        "",
        "| Escenario | Categoría | Resultado |",
        "|---|---|---|",
    ]
    for r in resultados:
        veredicto = "pasa" if not r["motivos"] else "; ".join(r["motivos"])
        lineas.append(f"| {r['id']} | {r['categoria']} | {veredicto} |")
    return "\n".join(lineas)


def con_forma_de_secreto(texto):
    return bool(CLAVE_GOOGLE.search(texto) or ASIGNACION.search(texto))


def armar(zona, previo):
    """Reemplaza solo lo que hay entre las marcas y deja intacto lo de antes y lo de despues."""
    if previo and INICIO in previo and FIN in previo:
        antes, _, resto = previo.partition(INICIO)
        _, _, despues = resto.partition(FIN)
        return f"{antes}{INICIO}\n{zona}\n{FIN}{despues}"
    return f"# Registro de ejecución\n\n{INICIO}\n{zona}\n{FIN}\n\n{PARTE_MANUAL}"


def main():
    try:
        httpx2.get(ee.DESTINOS["interfaz"] + "/salud", timeout=5)
    except httpx2.HTTPError:
        print("La solución no responde: levanta la composición (docker compose up -d --wait)")
        return 1
    zona = zona_automatica()
    previo = REGISTRO.read_text(encoding="utf-8") if REGISTRO.exists() else ""
    texto = armar(zona, previo)
    if con_forma_de_secreto(texto):
        print("El registro tiene forma de secreto: no se escribio.")
        return 1
    REGISTRO.write_text(texto, encoding="utf-8")
    print(f"Registro escrito en {REGISTRO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
