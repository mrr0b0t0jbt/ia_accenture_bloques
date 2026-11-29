"""Capa HTTP: la aplicación FastAPI y un endpoint por funcionalidad. Sin lógica de negocio: cada endpoint llama a servicio.logica."""
from fastapi import FastAPI

from servicio import errores, logica
from servicio.esquemas import Consulta, ErrorRespuesta, Respuesta, Salud

app = FastAPI(
    title="Asistente de vulnerabilidades",
    version="0.2.0",
    description="Responde preguntas sobre avisos de vulnerabilidades con las fuentes que las respaldan.",
)
errores.registrar(app)


@app.get("/salud", response_model=Salud, tags=["sistema"], summary="Comprobar el servicio")
def salud():
    """Indica que el proceso está vivo; no usa ningún modelo ni el índice."""
    return Salud(estado="ok")


@app.post(
    "/consultas",
    response_model=Respuesta,
    tags=["consultas"],
    summary="Consultar los avisos",
    responses={
        422: {"model": ErrorRespuesta, "description": "Entrada invalida."},
        500: {"model": ErrorRespuesta, "description": "Error interno del servicio."},
    },
)
def consultar(consulta: Consulta):
    """Devuelve la respuesta y los documentos que la respaldan."""
    texto, fuentes = logica.responder(consulta.pregunta)
    return Respuesta(respuesta=texto, fuentes=fuentes)
