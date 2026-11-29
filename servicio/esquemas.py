"""Contrato del servicio web: qué entra y qué sale de cada endpoint (modelos de Pydantic con descripciones y ejemplos)."""
from pydantic import BaseModel, Field


class Consulta(BaseModel):
    pregunta: str = Field(
        description="Pregunta del usuario, en lenguaje natural.",
        examples=["¿En cuánto tiempo hay que mitigar la vulnerabilidad de la cola de mensajes?"],
    )


class Respuesta(BaseModel):
    respuesta: str = Field(description="Texto de la respuesta; si ningún fragmento válido la respalda, lo declara.")
    fuentes: list[str] = Field(description="Documentos que respaldan la respuesta; vacía si no hay.")


class Salud(BaseModel):
    estado: str = Field(description="Estado del servicio: \"ok\" si el proceso está vivo.")
