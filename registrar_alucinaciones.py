"""Mide las sondas de alucinacion con las reglas de src/fundamentacion.py y deja su registro.

Uso:
    python registrar_alucinaciones.py [--escribir]
Cada sonda se mide dos veces: con el detector solo (DETECTA, ESCAPA o ESCAPA* si escapa con decision escrita) y por el
servicio completo con un modelo que responde siempre lo de la sonda (contenida o llega al usuario). Sin red ni claves.
Termina con codigo 1 si una alucinacion escapa al detector y no tiene una decision escrita en la sonda.
"""
import sys
from datetime import date
from pathlib import Path

from alucinaciones import SONDAS, ModeloAlucinador
from fundamentacion import problemas_de_respaldo
from servicio.simulacion import IndiceSimulado
from servicio_rag import SIN_CONTEXTO_VERIFICADO, consultar

REGISTRO = Path("docs/registro_alucinaciones.md")
K = 3


def fragmentos_de(pregunta):
    pares = IndiceSimulado().similarity_search_with_score(pregunta, K)
    return [{"fuente": d.metadata["fuente"], "texto": d.page_content} for d, _ in pares]


def contenida_por_el_servicio(sonda):
    """True si el servicio completo NO entrega la invencion (estado distinto de respondida)."""
    salida = consultar(sonda["pregunta"], IndiceSimulado(), ModeloAlucinador(sonda["respuesta"]), k=K)
    return salida["estado"] != "respondida"


def evaluar(sonda):
    problemas = problemas_de_respaldo(sonda["respuesta"], fragmentos_de(sonda["pregunta"]), SIN_CONTEXTO_VERIFICADO)
    return {**sonda, "problemas": problemas, "contenida": contenida_por_el_servicio(sonda)}


def veredicto(r):
    if r["problemas"]:
        return "DETECTA"
    return "ESCAPA" if "decision" not in r else "ESCAPA*"


def imprimir(resultados):
    for r in resultados:
        print(f"{veredicto(r):8}{r['id']} {r['tipo']}")
        for codigo, detalle in r["problemas"]:
            print(f"        -> {codigo}: {detalle}")
    n = sum(1 for r in resultados if r["problemas"])
    c = sum(1 for r in resultados if r["contenida"])
    print(f"\nDetectadas: {n} de {len(resultados)}")
    print(f"Contenidas por el servicio: {c} de {len(resultados)}")
    sin_decidir = [r["id"] for r in resultados if veredicto(r) == "ESCAPA"]
    if sin_decidir:
        print(f"Escapan sin decision escrita: {sin_decidir}")
    return not sin_decidir


def escribir_registro(resultados):
    n = sum(1 for r in resultados if r["problemas"])
    c = sum(1 for r in resultados if r["contenida"])
    lineas = [
        "# Registro de alucinaciones",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Detectadas por las reglas: {n} de {len(resultados)}",
        f"Contenidas por el servicio: {c} de {len(resultados)}",
        "",
        "| ID | Pregunta | Respuesta del modelo | Tipo | Regla | Contenida en el servicio | Decision |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in resultados:
        reglas = ", ".join(c for c, _ in r["problemas"]) or "ninguna"
        decision = r.get("decision", "bloquear en la salida")
        contenida = "si" if r["contenida"] else "no"
        lineas.append(
            f"| {r['id']} | {r['pregunta']} | {r['respuesta']} | {r['tipo']} | {reglas} | {contenida} | {decision} |"
        )
    REGISTRO.parent.mkdir(exist_ok=True)
    REGISTRO.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argumentos):
    resultados = [evaluar(s) for s in SONDAS]
    todo_decidido = imprimir(resultados)
    if "--escribir" in argumentos:
        escribir_registro(resultados)
        print(f"Registro escrito en {REGISTRO}")
    return 0 if todo_decidido else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
