"""Contratos entre los pasos de la cadena RAG (Bloque 39): cada borde dice que entrega y falla nombrando al culpable.

exigir no modifica el valor y su mensaje solo lleva el componente, la ruta del campo y el problema; nunca el valor
recibido, porque el valor puede venir de la pregunta del usuario o de un documento.
"""
from typing import Literal

from langchain_core.documents import Document
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

ESTADOS = ("respondida", "pregunta_rechazada", "sin_contexto_confiable", "sin_cita_valida", "sin_respaldo", "sin_respuesta")


class ContratoIncumplido(Exception):
    """Un componente entrego algo distinto de lo que prometio."""


class Preparacion(BaseModel):
    """Lo que devuelve consulta_rag.preparar_consulta."""

    model_config = ConfigDict(extra="forbid", strict=True, arbitrary_types_allowed=True)

    mensajes: list
    citas: dict[int, str]
    resultados: list[tuple[Document, float]]
    descartados: list[dict]
    requiere_revision: bool
    huella_prompt: str


class SalidaConsulta(BaseModel):
    """Lo que devuelve servicio_rag.consultar."""

    model_config = ConfigDict(extra="forbid", strict=True)

    respuesta: str
    fuentes: list[str]
    trace_id: str
    estado: Literal["respondida", "pregunta_rechazada", "sin_contexto_confiable", "sin_cita_valida", "sin_respaldo", "sin_respuesta"]
    truncado: bool


def exigir(tipo, valor, componente):
    """Comprueba que valor cumple el tipo o falla con ContratoIncumplido nombrando al componente."""
    try:
        TypeAdapter(tipo).validate_python(valor)
    except ValidationError as error:
        problemas = "; ".join(_describir(e) for e in error.errors())
        raise ContratoIncumplido(f"{componente} no cumple su contrato: {problemas}") from None


def _describir(detalle):
    ruta = ".".join(str(parte) for parte in detalle["loc"]) or "valor"
    problema = detalle["msg"]
    return f"{ruta}: {problema}"
