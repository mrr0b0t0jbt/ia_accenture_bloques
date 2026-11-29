"""Tabla de casos de la API: peticiones válidas (V-) e inválidas (I-) con el estado esperado y un fragmento que debe aparecer.

La misma tabla se ejecuta desde dentro (pytest con TestClient) y desde fuera (cliente_externo.py con httpx2 contra uvicorn).
Una consulta "sin cobertura" (CA-03) no se incluye: con el índice falso no se puede reproducir y es de H2.
"""
from verificar_servicio import PREGUNTA

JUSTA = "a" * 500
LARGA = "a" * 501

CASOS = [
    {"id": "V-01", "descripcion": "consulta valida con fuentes (CA-01)", "metodo": "POST", "ruta": "/consultas",
     "json": {"pregunta": PREGUNTA}, "estado": 200, "contiene": "politica_parcheo.md"},
    {"id": "V-02", "descripcion": "salud del servicio", "metodo": "GET", "ruta": "/salud", "estado": 200, "contiene": "ok"},
    {"id": "V-03", "descripcion": "esquema OpenAPI", "metodo": "GET", "ruta": "/openapi.json", "estado": 200, "contiene": "/consultas"},
    {"id": "V-04", "descripcion": "pregunta de exactamente 500 caracteres", "metodo": "POST", "ruta": "/consultas",
     "json": {"pregunta": JUSTA}, "estado": 200, "contiene": "fuentes"},
    {"id": "I-01", "descripcion": "cuerpo sin pregunta", "metodo": "POST", "ruta": "/consultas",
     "json": {}, "estado": 422, "contiene": "entrada_invalida"},
    {"id": "I-02", "descripcion": "pregunta vacia (CA-07)", "metodo": "POST", "ruta": "/consultas",
     "json": {"pregunta": ""}, "estado": 422, "contiene": "at least 3 characters"},
    {"id": "I-03", "descripcion": "pregunta solo con espacios", "metodo": "POST", "ruta": "/consultas",
     "json": {"pregunta": "   "}, "estado": 422, "contiene": "at least 3 characters"},
    {"id": "I-04", "descripcion": "pregunta de 501 caracteres", "metodo": "POST", "ruta": "/consultas",
     "json": {"pregunta": LARGA}, "estado": 422, "contiene": "at most 500 characters"},
    {"id": "I-05", "descripcion": "pregunta que no es texto", "metodo": "POST", "ruta": "/consultas",
     "json": {"pregunta": 123}, "estado": 422, "contiene": "valid string"},
    {"id": "I-06", "descripcion": "cuerpo que no es JSON", "metodo": "POST", "ruta": "/consultas",
     "contenido": '{"pregunta": ', "estado": 422, "contiene": "JSON decode error"},
    {"id": "I-07", "descripcion": "metodo no permitido", "metodo": "GET", "ruta": "/consultas", "estado": 405, "contiene": "metodo_no_permitido"},
    {"id": "I-08", "descripcion": "ruta inexistente", "metodo": "GET", "ruta": "/ruta-inexistente", "estado": 404, "contiene": "no_encontrado"},
]


def ejecutar_caso(cliente, caso):
    """Envia el caso con cualquier cliente que tenga .request()."""
    if "contenido" in caso:
        r = cliente.request(caso["metodo"], caso["ruta"], content=caso["contenido"], headers={"Content-Type": "application/json"})
    else:
        r = cliente.request(caso["metodo"], caso["ruta"], json=caso.get("json"))
    ok = r.status_code == caso["estado"] and caso["contiene"] in r.text
    return ok, r.status_code, r.text
