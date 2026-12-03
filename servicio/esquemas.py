"""Contrato del servicio web: qué entra y qué sale de cada endpoint (modelos de Pydantic con descripciones y ejemplos)."""
from pydantic import BaseModel, ConfigDict, Field

from recuperacion import MAX_LONGITUD_PREGUNTA


class Consulta(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    pregunta: str = Field(
        min_length=3,
        max_length=MAX_LONGITUD_PREGUNTA,
        description=f"Pregunta del usuario, en lenguaje natural, entre 3 y {MAX_LONGITUD_PREGUNTA} caracteres.",
        examples=["¿En cuánto tiempo hay que mitigar la vulnerabilidad de la cola de mensajes?"],
    )


class Respuesta(BaseModel):
    respuesta: str = Field(description="Texto de la respuesta; si ningún fragmento válido la respalda, lo declara.")
    fuentes: list[str] = Field(description="Documentos que respaldan la respuesta; vacía si no hay.")


class Salud(BaseModel):
    estado: str = Field(description="Estado del servicio: \"ok\" si el proceso está vivo.")
    entorno: str = Field(description="Entorno de ejecución (ENTORNO): \"desarrollo\" o \"produccion\"; es configuración, no un secreto.")
    modelo: str = Field(description="\"configurado\" si hay clave del modelo (CLAUDE_API_KEY), \"sin clave\" si no; nunca muestra la clave.")
    embeddings: str = Field(description="\"configurado\" si hay clave de los embeddings (GEMINI_API_KEY), \"sin clave\" si no; nunca muestra la clave.")


class CampoInvalido(BaseModel):
    campo: str = Field(description="Campo que no cumple el formato; \"cuerpo\" si el problema es el cuerpo entero.")
    problema: str = Field(description="Qué regla no cumple el campo (sin repetir el valor recibido).")


class ErrorRespuesta(BaseModel):
    codigo: str = Field(description="Código estable del error, p. ej. \"entrada_invalida\" o \"error_interno\".")
    mensaje: str = Field(description="Descripción breve del error para una persona.")
    campos: list[CampoInvalido] | None = Field(default=None, description="Campos inválidos; solo en los errores de entrada (422).")
