"""Capa HTTP: la aplicación FastAPI y un endpoint por funcionalidad. Sin lógica de negocio: cada endpoint llama a servicio.logica."""
from fastapi import FastAPI

from servicio import logica
from servicio.esquemas import Consulta, Respuesta, Salud

app = FastAPI(
    title="Asistente de vulnerabilidades",
    version="0.1.0",
    description="Responde preguntas sobre avisos de vulnerabilidades con las fuentes que las respaldan.",
)


@app.get("/salud", response_model=Salud, tags=["sistema"], summary="Comprobar el servicio")
def salud():
    """Indica que el proceso está vivo; no usa ningún modelo ni el índice."""
    return Salud(estado="ok")


@app.post("/consultas", response_model=Respuesta, tags=["consultas"], summary="Consultar los avisos")
def consultar(consulta: Consulta):
    """Devuelve la respuesta y los documentos que la respaldan."""
    texto, fuentes = logica.responder(consulta.pregunta)
    return Respuesta(respuesta=texto, fuentes=fuentes)
