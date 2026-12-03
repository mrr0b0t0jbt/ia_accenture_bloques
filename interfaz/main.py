"""Interfaz minima del asistente (Bloque 38): una pagina y un reenvio a la API; no tiene logica propia.

Lee API_URL cuando se pide (http://api:8000 dentro de Compose: la direccion es el nombre del servicio).
La pregunta viaja en el cuerpo de un POST y no se registra en ningun lado: en la URL quedaria en los registros de acceso.
"""
import json
import os
import urllib.error
import urllib.request

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

TIMEOUT = 60  # segundos: una consulta real espera al modelo
NO_DISPONIBLE = {"codigo": "api_no_disponible", "mensaje": "No se pudo contactar a la API."}
NO_ES_JSON = {"codigo": "respuesta_invalida", "mensaje": "La API respondio algo que no es JSON."}

app = FastAPI(title="Interfaz del asistente de vulnerabilidades")

PAGINA = """<!doctype html>
<html lang="es">
<meta charset="utf-8">
<title>Asistente de vulnerabilidades</title>
<h1>Asistente de vulnerabilidades</h1>
<input id="q" size="60" placeholder="Escribe tu pregunta">
<button onclick="preguntar()">Preguntar</button>
<pre id="r"></pre>
<script>
async function preguntar() {
  const r = await fetch("/preguntar", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({pregunta: document.getElementById("q").value}),
  });
  document.getElementById("r").textContent = JSON.stringify(await r.json(), null, 2);
}
</script>
"""


def api_url():
    return os.environ.get("API_URL", "http://api:8000")


def reenviar(cuerpo):
    """Envia el cuerpo tal cual a la API y devuelve (estado, JSON); los errores de la API pasan sin cambios."""
    peticion = urllib.request.Request(
        api_url() + "/consultas", data=cuerpo, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(peticion, timeout=TIMEOUT) as r:
            estado, datos = r.status, r.read()
    except urllib.error.HTTPError as error:
        estado, datos = error.code, error.read()
    except OSError:
        return 502, NO_DISPONIBLE
    try:
        return estado, json.loads(datos)
    except ValueError:
        return 502, NO_ES_JSON


@app.get("/", response_class=HTMLResponse)
def inicio():
    return PAGINA


@app.get("/salud")
def salud():
    return {"estado": "ok", "api": api_url()}


@app.post("/preguntar")
async def preguntar(request: Request):
    estado, cuerpo = await run_in_threadpool(reenviar, await request.body())
    return JSONResponse(cuerpo, status_code=estado)
