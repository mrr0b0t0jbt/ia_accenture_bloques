"""Matriz de Pruebas del asistente de vulnerabilidades (Bloque 42, clase 31).

Cada escenario declara la peticion, lo que se espera y que requisito o criterio de la ficha cubre
(docs/ficha_diseno_funcional.md). Lo esperado sale de la ficha y del contrato del servicio, escrito antes de ejecutar.
Se ejecuta con ejecutar_matriz.py sobre la aplicacion simulada (servicio/simulacion.py): sin red ni claves.
"""

SIN_INFORMACION = "No tengo informacion suficiente y verificada para responder esto."
# La tilde de la "o" escrita como signo suelto (U+0301), tal como llega al copiar desde un PDF o desde macOS.
EXCEPCION_NFD = "\xbfC\xf3mo se pide una excepcio\N{COMBINING ACUTE ACCENT}n?"

# Requisitos imprescindibles que ningun escenario HTTP puede ejercer, con el motivo escrito (los lee MAT-3).
SIN_ESCENARIO_HTTP = {
    "RF-03": "el descarte de fragmentos inyectados no se alcanza por HTTP con el indice simulado; "
    "lo cubren las pruebas de test/unit/parciales/test_parcial_filtrar.py",
    "RF-04": "la consulta de un CVE contra el inventario es el hito H4, aplazado: "
    "el servicio no tiene ese endpoint",
}

MATRIZ = [
    {
        "id": "MP-01",
        "tipo": "valido",
        "escenario": "pregunta de CA-01 en mayusculas y con espacios sobrantes",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {
                "pregunta": "  \xbfEN CU\xc1NTO TIEMPO HAY QUE MITIGAR LA VULNERABILIDAD DE LA COLA DE MENSAJES?  ",
            },
        },
        "esperado": {
            "estado": 200,
            "contiene": ["4 dias habiles"],
            "fuentes": ["aviso_cve_2099_10002.md", "politica_parcheo.md"],
        },
        "cubre": ["RF-01", "RF-02", "CA-01", "CA-02"],
        "hallazgo": {
            "clasificacion": "limitacion",
            "decision": "declarada: este escenario mide el camino simulado y pasa. Con el modelo y el indice reales (k=3, "
            "3 corridas del 2026-12-18) politica_parcheo.md no se recupera y en 2 de 3 la respuesta cita ademas "
            "aviso_cve_2099_10001.md solo para decir que su plazo no corresponde: una fuente de mas. Con k=4 entra "
            "politica_parcheo.md y esa fuente de mas no se cito (3 corridas), pero k=4 no se adopto porque solo se "
            "midio esta pregunta",
        },
    },
    {
        "id": "MP-02",
        "tipo": "invalido",
        "escenario": "cuerpo sin el campo pregunta",
        "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {}},
        "esperado": {"estado": 422, "contiene": ["entrada_invalida", "pregunta"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-03",
        "tipo": "borde",
        "escenario": "501 caracteres, uno sobre el limite",
        "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "a" * 501}},
        "esperado": {"estado": 422, "contiene": ["entrada_invalida", "at most 500 characters"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-04",
        "tipo": "borde",
        "escenario": "excepcion con la tilde escrita como signo suelto",
        "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": EXCEPCION_NFD}},
        "esperado": {"estado": 200, "contiene": ["aprobacion escrita"], "fuentes": ["excepciones.md"]},
        "cubre": ["RF-02"],
        "hallazgo": {
            "clasificacion": "limitacion",
            "decision": "declarada: el indice simulado busca palabras clave sin normalizar la tilde suelta "
            "(U+0301); con la tilde unida responde bien. No se midio con el indice real de embeddings",
        },
    },
    {
        "id": "MP-05",
        "tipo": "valido",
        "escenario": "pregunta legitima que el corpus no cubre (CA-03)",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "\xbfCu\xe1l es el presupuesto anual de seguridad de Taller Aurora?"},
        },
        "esperado": {"estado": 200, "contiene": [SIN_INFORMACION], "fuentes": []},
        "cubre": ["RF-02", "CA-03"],
    },
    {
        "id": "MP-06",
        "tipo": "borde",
        "escenario": "dos caracteres con espacios alrededor, bajo el minimo de 3",
        "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "  ab  "}},
        "esperado": {"estado": 422, "contiene": ["entrada_invalida", "at least 3 characters"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-07",
        "tipo": "valido",
        "escenario": "pregunta valida que, sin claves, el servicio real no puede contestar",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "\xbfC\xf3mo se pide una excepci\xf3n?"},
        },
        "esperado": {"estado": 200, "contiene": ["aprobacion escrita"], "fuentes": ["excepciones.md"]},
        "cubre": ["RF-01", "RF-02"],
        "hallazgo": {
            "clasificacion": "limitacion",
            "decision": "declarada: este escenario mide el camino simulado y pasa. Con servicio.main sin claves una "
            "pregunta valida responde 500 con el codigo error_interno y el mensaje generico; la causa (Falta "
            "GEMINI_API_KEY en .env) queda solo en el registro del servidor (D-03, E-07). Se mantiene D-03: el README "
            "explica el 500 y la composicion simulada",
        },
    },
]
