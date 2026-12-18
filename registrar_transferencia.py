"""Escribe docs/prueba_transferencia.md desde transferencia.py (Bloque 45, parte B).

Uso (desde la raiz del repositorio):
    PYTHONPATH=src:. python registrar_transferencia.py             # resumen
    PYTHONPATH=src:. python registrar_transferencia.py --escribir  # escribe el registro
La huella cambia si cambia el lector, una pasada o una observacion; las tareas y la fecha no entran en ella.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import transferencia as t

REGISTRO = Path("docs/prueba_transferencia.md")


def huella():
    datos = {
        "lector": t.LECTOR,
        "pasadas": t.PASADAS,
        "observaciones": t.OBSERVACIONES,
    }
    texto = json.dumps(datos, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:12]


def cumple(pasada):
    return (
        pasada["llego_a_respuesta"]
        and pasada["minutos"] <= t.META["minutos"]
        and pasada["preguntas_al_autor"] <= t.META["preguntas"]
    )


def celda(texto):
    """Texto de una celda de tabla: sin barras ni saltos de linea, que romperian la fila."""
    return str(texto).replace("|", "/").replace("\n", " ").strip()


def resumen():
    lineas = []
    if not t.PASADAS:
        lineas.append("sin pasadas: la prueba con una persona real esta pendiente")
    for p in t.PASADAS:
        veredicto = "cumple la meta" if cumple(p) else "no cumple"
        lineas.append(
            f"pasada {p['numero']}: {p['minutos']} min, "
            f"{p['preguntas_al_autor']} preguntas, {veredicto}"
        )
    estados = [o.get("estado") for o in t.OBSERVACIONES]
    resueltas = estados.count("resuelta")
    declaradas = len(estados) - resueltas
    lineas.append(
        f"{len(t.OBSERVACIONES)} observaciones: {resueltas} "
        f"resueltas, {declaradas} declaradas"
    )
    return lineas


def escribir_registro():
    lineas = [
        "# Prueba de transferencia",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Lector: {celda(t.LECTOR) if t.LECTOR else '(sin lector todavia)'}",
        "Meta: llegar a la primera respuesta en "
        f"{t.META['minutos']} minutos o menos y sin preguntas.",
        f"Huella del registro: {huella()}",
        "",
    ]
    if not t.PASADAS:
        lineas += [
            "Estado: PENDIENTE. Ninguna persona hizo todavia la prueba, y no se inventan observaciones. "
            "Hasta que exista una pasada real, `verificar_transferencia.py` falla TRA-2 a proposito.",
            "",
        ]
    lineas += [
        "## Tareas de la sesion",
        "",
        "| # | Tarea | Termina cuando |",
        "|---|-------|----------------|",
    ]
    for tarea in t.TAREAS:
        lineas.append(f"| {tarea['numero']} | {celda(tarea['tarea'])} | {celda(tarea['termina'])} |")
    lineas += [
        "",
        "## Pasadas",
        "",
        "| Pasada | Minutos | Preguntas al autor | Resultado |",
        "|--------|---------|--------------------|-----------|",
    ]
    for p in t.PASADAS:
        veredicto = "cumple" if cumple(p) else "no cumple"
        lineas.append(
            f"| {p['numero']} | {p['minutos']} | "
            f"{p['preguntas_al_autor']} | {veredicto} |"
        )
    lineas += [
        "",
        "## Observaciones",
        "",
        "| ID | Pasada | Momento | Que paso | Causa | Arreglo | Estado |",
        "|----|--------|---------|----------|-------|---------|--------|",
    ]
    for o in t.OBSERVACIONES:
        lineas.append(
            f"| {o['id']} | {o['pasada']} | {celda(o['momento'])} | "
            f"{celda(o['que_paso'])} | {o['causa']} | {celda(o['arreglo'])} | "
            f"{o['estado']} |"
        )
    REGISTRO.parent.mkdir(exist_ok=True)
    REGISTRO.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argumentos):
    for linea in resumen():
        print(linea)
    if "--escribir" in argumentos:
        escribir_registro()
        print(f"registro escrito en {REGISTRO}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
