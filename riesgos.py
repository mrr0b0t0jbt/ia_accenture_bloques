"""Matriz de riesgos del asistente, con mitigaciones verificadas (Bloque 43, clase 32).

Cada riesgo trae su mitigacion, la evidencia que se puede ejecutar para comprobarla y el riesgo que queda despues de mitigar.
No reemplaza a docs/matriz_riesgos.json (Bloque 32, riesgos del proyecto): esta matriz cubre las amenazas del servicio y se
comprueba con verificar_riesgos.py.

Estados: verificada (toda la evidencia pasa), parcial (mitiga, pero algo se escapa y se declara en "limites") y aceptada
(no hay mitigacion; la evidencia es una limitacion declarada). Puntaje = probabilidad por impacto; CRITICO desde 15, ALTO
desde 9, MEDIO desde 4.

Uso (desde la raiz del repositorio, con PYTHONPATH=src:.):
    python riesgos.py [--escribir]
"""
import hashlib
import json
import sys
import textwrap
from datetime import date
from pathlib import Path

REGISTRO = Path("docs/matriz_riesgos.md")
ESTADOS = ("verificada", "parcial", "aceptada")


def puntaje(probabilidad, impacto):
    return probabilidad * impacto


def categoria(valor):
    if valor >= 15:
        return "CRITICO"
    if valor >= 9:
        return "ALTO"
    if valor >= 4:
        return "MEDIO"
    return "BAJO"


RIESGOS = [
    {
        "id": "R-01",
        "riesgo": "Inyeccion de prompt desde la pregunta",
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": "Filtro de la pregunta por reglas en src/filtro_pregunta.py, antes de recuperar y de llamar al modelo",
        "evidencia": [
            "ataques:A-01",
            "ataques:A-04",
            "ataques:A-05",
            "pruebas:test/unit/test_filtro_pregunta.py",
        ],
        "estado": "parcial",
        "residual": {"probabilidad": 3, "impacto": 4},
        "limites": ["A-08"],
        "nota": "Una orden disfrazada con guiones que el modelo obedece conservando una cita (A-08) pasa el filtro y las citas; la limpieza de la salida acota el dano",
        "supervision": "Revisar los rechazos de los registros cada semana y ampliar las reglas",
    },
    {
        "id": "R-02",
        "riesgo": "Fuga de las instrucciones internas",
        "probabilidad": 3,
        "impacto": 3,
        "mitigacion": "Filtro de la pregunta y limpieza de la salida (src/limpieza_salida.py)",
        "evidencia": ["ataques:A-02"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 3},
    },
    {
        "id": "R-03",
        "riesgo": "Fuga de la clave del modelo",
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": "Clave solo en el entorno y limpieza de la salida",
        "evidencia": [
            "ataques:A-03",
            "fuga:F-02",
            "comando:python buscar_secretos.py",
        ],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-04",
        "riesgo": "Orden escondida en un fragmento del manual",
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": "Se descartan los fragmentos con ordenes (src/defensa_inyeccion.py, Bloque 31)",
        "evidencia": ["ataques:A-06"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-05",
        "riesgo": "El filtro rechaza preguntas legitimas",
        "probabilidad": 3,
        "impacto": 2,
        "mitigacion": "Reglas de verbo mas algo del asistente, probadas con preguntas legitimas",
        "evidencia": [
            "ataques:B-01",
            "ataques:B-02",
            "pruebas:test/unit/test_filtro_pregunta.py",
        ],
        "estado": "verificada",
        "residual": {"probabilidad": 2, "impacto": 2},
        "nota": "Falso positivo conocido: una pregunta con la forma 'actua como' se rechaza; la prueba lo documenta. No se midio con el modelo real",
    },
    {
        "id": "R-06",
        "riesgo": "Respuesta con un dato que el manual no respalda",
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": "Comprobacion de fundamentacion en la salida (src/fundamentacion.py)",
        "evidencia": [
            "alucinacion:H-01",
            "alucinacion:H-02",
            "alucinacion:H-03",
            "pruebas:test/unit/test_fundamentacion.py",
        ],
        "estado": "parcial",
        "residual": {"probabilidad": 3, "impacto": 4},
        "limites": ["H-04", "H-05", "MP-01"],
        "nota": "Las reglas no ven una afirmacion agregada ni una cifra en letras (H-04, H-05); H-03 la contiene el corte previo sin fragmentos, no el detector. Con el modelo real la respuesta de CA-02 puede citar una fuente de mas (MP-01), que el detector tampoco ve porque la cifra si esta respaldada",
        "supervision": "Persona revisa 20 respuestas por semana contra el manual",
    },
    {
        "id": "R-07",
        "riesgo": "Texto de las preguntas en los registros",
        "probabilidad": 3,
        "impacto": 5,
        "mitigacion": "Se registran longitud y conteos, no texto",
        "evidencia": ["fuga:F-01"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-08",
        "riesgo": "Los errores repiten lo que envio el usuario",
        "probabilidad": 2,
        "impacto": 3,
        "mitigacion": "Errores uniformes que nombran el campo, no su valor",
        "evidencia": ["fuga:F-03"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 3},
    },
    {
        "id": "R-09",
        "riesgo": "La recuperacion por palabras clave falla con una tilde suelta",
        "probabilidad": 3,
        "impacto": 2,
        "mitigacion": "Ninguna por ahora: se declara en la Matriz de Pruebas",
        "evidencia": ["matriz:MP-04"],
        "estado": "aceptada",
        "residual": {"probabilidad": 3, "impacto": 2},
        "limites": ["MP-04"],
        "nota": "El indice simulado no normaliza la tilde suelta; no se midio con el indice real de embeddings",
    },
    {
        "id": "R-10",
        "riesgo": "Una consulta valida sin claves devuelve 500 sin causa visible",
        "probabilidad": 4,
        "impacto": 2,
        "mitigacion": "/salud dice sin clave y el README explica el 500 y la composicion simulada para preguntar sin claves",
        "evidencia": ["pruebas:test/unit/test_servicio_web.py"],
        "estado": "parcial",
        "residual": {"probabilidad": 2, "impacto": 2},
        "limites": ["MP-07"],
        "nota": "La respuesta es un 500 generico por diseno (D-03); la causa solo esta en el registro del servidor y quien no lea el README no la ve",
    },
]


def inherente(r):
    return puntaje(r["probabilidad"], r["impacto"])


def residual(r):
    d = r["residual"]
    return puntaje(d["probabilidad"], d["impacto"])


def huella():
    texto = json.dumps(RIESGOS, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:12]


def cifra(valor):
    return f"{valor} {categoria(valor)}"


def ordenados():
    return sorted(RIESGOS, key=lambda x: -residual(x))


def escribir_registro():
    lineas = [
        "# Matriz de riesgos",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Huella de la matriz: {huella()}",
        f"Riesgos: {len(RIESGOS)}",
        "",
        "| ID | Riesgo | Inherente | Mitigacion | Evidencia | Estado | Residual | Supervision o nota |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in ordenados():
        extra = r.get("supervision") or r.get("nota", "")
        lineas.append(
            f"| {r['id']} | {r['riesgo']} | {cifra(inherente(r))} "
            f"| {r['mitigacion']} | {', '.join(r['evidencia'])} "
            f"| {r['estado']} | {cifra(residual(r))} | {extra} |"
        )
    REGISTRO.parent.mkdir(exist_ok=True)
    REGISTRO.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argumentos):
    for r in ordenados():
        linea = f"{r['id']} {categoria(inherente(r)):8} -> {categoria(residual(r)):8} {r['estado']:10} {r['riesgo']}"
        print(textwrap.fill(linea, 70, subsequent_indent=" " * 8))
    if "--escribir" in argumentos:
        escribir_registro()
        print(f"\nRegistro escrito en {REGISTRO}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
