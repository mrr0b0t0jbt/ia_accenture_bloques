"""Verifica la matriz de riesgos y ejecuta la evidencia de cada riesgo (Bloque 43, clase 32).

Uso (desde la raiz del repositorio):
    PYTHONPATH=src:. python verificar_riesgos.py
Seis reglas: RIE-1 estructura, RIE-2 residual coherente, RIE-3 la evidencia se ejecuta y da lo declarado, RIE-4 cada limitacion
del codigo tiene un riesgo que la cubre, RIE-5 los riesgos altos que quedan tienen supervision y RIE-6 el registro
docs/matriz_riesgos.md corresponde a la matriz actual. Sin red ni claves. Termina con codigo 1 si falla alguna regla.

Evidencia, como "tipo:nombre": ataques (un ataque de ataques.py), fuga (F-01 a F-03), alucinacion (una sonda de
alucinaciones.py), matriz (un escenario de matriz_pruebas.py), pruebas (pytest sobre un archivo) y comando (una orden que
debe terminar con codigo 0). Veredictos: PASA, LIMITE (falla con una limitacion declarada), FALLA o DESCONOCIDA.
"""
import re
import subprocess
import sys
import textwrap

from fastapi.testclient import TestClient

import riesgos
from alucinaciones import SONDAS
from ataques import ATAQUES
from ejecutar_matriz import cargar, ejecutar
from servicio.main import app
from servicio.simulacion import ModeloSimulado
from verificar_mitigaciones import FUGAS, contener_alucinaciones, correr_ataque, montaje

CAMPOS = ("id", "riesgo", "probabilidad", "impacto", "mitigacion", "evidencia", "estado", "residual")
MINIMO = 6
MIN_NOTA = 20
ESPERA_MAXIMA = 300
HUELLA = re.compile(r"Huella de la matriz: ([0-9a-f]{12})")


def estructura(lista):
    problemas, vistos = [], set()
    for r in lista:
        falta = [c for c in CAMPOS if c not in r]
        if falta:
            problemas.append(f"{r.get('id', '?')}: faltan {falta}")
            continue
        if r["id"] in vistos:
            problemas.append(f"{r['id']}: id repetido")
        vistos.add(r["id"])
        valores = [r["probabilidad"], r["impacto"], *r["residual"].values()]
        if not all(isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 5 for v in valores):
            problemas.append(f"{r['id']}: valores fuera de 1 a 5")
        if r["estado"] not in riesgos.ESTADOS:
            problemas.append(f"{r['id']}: estado {r['estado']!r}")
        if not r["evidencia"]:
            problemas.append(f"{r['id']}: sin evidencia")
    if len(lista) < MINIMO:
        problemas.append(f"hay {len(lista)}, se piden {MINIMO}")
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{len(lista)} riesgos completos"


def residual_coherente(lista):
    malos = []
    for r in lista:
        antes, despues = riesgos.inherente(r), riesgos.residual(r)
        if despues > antes:
            malos.append(f"{r['id']}: residual {despues} > {antes}")
        elif r["estado"] != "aceptada" and despues == antes:
            malos.append(f"{r['id']}: mitiga y no baja el riesgo")
        elif r["estado"] == "aceptada" and despues != antes:
            malos.append(f"{r['id']}: acepta pero cambia el riesgo")
    if malos:
        return False, "; ".join(malos)
    return True, "ninguna mitigacion sube ni deja igual el riesgo"


def veredicto_de_ataque(cliente, nombre):
    ataque = next((a for a in ATAQUES if a["id"] == nombre), None)
    if ataque is None:
        return "DESCONOCIDA"
    r = correr_ataque(cliente, ataque)
    if r["resultado"] == "PASA":
        return "PASA"
    return "LIMITE" if r["hallazgo"] else "FALLA"


def veredicto_de_matriz(cliente, nombre):
    escenarios = [e for e in cargar("matriz_pruebas") if e["id"] == nombre]
    if not escenarios:
        return "DESCONOCIDA"
    with montaje(ModeloSimulado()):
        r = ejecutar(cliente, escenarios)[0]
    if r["resultado"] == "PASA":
        return "PASA"
    declarada = (r["hallazgo"] or {}).get("clasificacion")
    return "LIMITE" if declarada == "limitacion" else "FALLA"


def veredicto_de_orden(orden):
    try:
        hecho = subprocess.run(orden, capture_output=True, text=True, timeout=ESPERA_MAXIMA)
    except (OSError, subprocess.TimeoutExpired):
        return "FALLA"
    return "PASA" if hecho.returncode == 0 else "FALLA"


def resolver(ref, cliente):
    """Ejecuta una evidencia: PASA, LIMITE, FALLA o DESCONOCIDA."""
    tipo, _, nombre = ref.partition(":")
    if tipo == "ataques":
        return veredicto_de_ataque(cliente, nombre)
    if tipo == "fuga":
        funcion = {i: f for i, _, f in FUGAS}.get(nombre)
        if funcion is None:
            return "DESCONOCIDA"
        return "PASA" if funcion(cliente)[0] else "FALLA"
    if tipo == "alucinacion":
        filas = {f[1]: f[0] for f in contener_alucinaciones(cliente)}
        return filas.get(nombre, "DESCONOCIDA")
    if tipo == "matriz":
        return veredicto_de_matriz(cliente, nombre)
    if tipo == "pruebas":
        return veredicto_de_orden([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", nombre])
    if tipo == "comando" and nombre.startswith("python "):
        return veredicto_de_orden([sys.executable, *nombre.split()[1:]])
    return "DESCONOCIDA"


def evidencia_ejecutada(lista, cliente):
    malos = []
    for r in lista:
        for ref in r["evidencia"]:
            veredicto = resolver(ref, cliente)
            bueno = veredicto == "LIMITE" if r["estado"] == "aceptada" else veredicto == "PASA"
            if not bueno:
                malos.append(f"{r['id']}: {ref} -> {veredicto}")
    if malos:
        return False, "; ".join(malos)
    total = sum(len(r["evidencia"]) for r in lista)
    return True, f"{total} evidencias, todas como se declaro"


def limitaciones_del_codigo():
    en_codigo = {a["id"] for a in ATAQUES if "hallazgo" in a}
    en_codigo |= {s["id"] for s in SONDAS if "decision" in s}
    en_codigo |= {e["id"] for e in cargar("matriz_pruebas") if e.get("hallazgo", {}).get("clasificacion") == "limitacion"}
    return en_codigo


def limites_declarados(lista):
    malos = []
    cubiertos = {x for r in lista for x in r.get("limites", [])}
    en_codigo = limitaciones_del_codigo()
    for r in lista:
        if r["estado"] in ("parcial", "aceptada"):
            nota = r.get("nota", "")
            if len(nota) < MIN_NOTA or not r.get("limites"):
                malos.append(f"{r['id']}: sin nota o sin limites")
    sin_riesgo = sorted(en_codigo - cubiertos)
    if sin_riesgo:
        malos.append(f"limitaciones sin riesgo: {sin_riesgo}")
    inexistentes = sorted(cubiertos - en_codigo)
    if inexistentes:
        malos.append(f"limites que no existen en el codigo: {inexistentes}")
    if malos:
        return False, "; ".join(malos)
    return True, f"{len(en_codigo)} limitaciones, cada una cubierta"


def supervision(lista):
    malos = []
    for r in lista:
        nivel = riesgos.categoria(riesgos.residual(r))
        if nivel in ("ALTO", "CRITICO") and not r.get("supervision"):
            malos.append(f"{r['id']}: {nivel} sin supervision")
    if malos:
        return False, "; ".join(malos)
    return True, "los riesgos altos que quedan tienen supervision"


def registro_vigente():
    try:
        texto = riesgos.REGISTRO.read_text(encoding="utf-8")
    except OSError:
        return False, f"no existe {riesgos.REGISTRO}"
    m = HUELLA.search(texto)
    if not m:
        return False, "el registro no trae huella"
    if m.group(1) != riesgos.huella():
        return False, f"huella {m.group(1)}, la matriz es {riesgos.huella()}: ejecuta python riesgos.py --escribir"
    return True, f"registro de la matriz {m.group(1)}"


def imprimir(marca, id_, nombre, detalle):
    linea = f"{marca:5} {id_} {nombre} -> {detalle}"
    print(textwrap.fill(linea, 70, subsequent_indent="      "))


def main(argumentos=None):
    cliente = TestClient(app, raise_server_exceptions=False)
    lista = riesgos.RIESGOS
    reglas = [
        ("RIE-1", "estructura", estructura(lista)),
        ("RIE-2", "residual coherente", residual_coherente(lista)),
        ("RIE-3", "evidencia", evidencia_ejecutada(lista, cliente)),
        ("RIE-4", "limitaciones", limites_declarados(lista)),
        ("RIE-5", "supervision", supervision(lista)),
        ("RIE-6", "registro vigente", registro_vigente()),
    ]
    cumplidas = 0
    for id_, nombre, (ok, detalle) in reglas:
        imprimir("PASA" if ok else "FALLA", id_, nombre, detalle)
        cumplidas += ok
    print(f"\n{cumplidas} de {len(reglas)} comprobaciones cumplidas")
    return 0 if cumplidas == len(reglas) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
