"""Configuración del servicio leída del entorno: nada se lee al importar este módulo, solo cuando alguien lo pide.

Secreto frente a configuración: las claves (CLAUDE_API_KEY, GEMINI_API_KEY) no tienen valor por omisión y nunca se
imprimen ni se devuelven por HTTP; ENTORNO es configuración y vale "desarrollo" si falta. En desarrollo las variables
pueden venir del archivo .env de la raíz (con override=False, así que una variable ya definida en el entorno manda);
dentro de la imagen no hay .env y solo cuentan las variables que entrega run, --env-file o la composición.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

RUTA_ENV = Path(__file__).resolve().parent.parent / ".env"
ESTADO_CONFIGURADO = "configurado"
ESTADO_SIN_CLAVE = "sin clave"


class ConfiguracionIncompleta(Exception):
    """Falta una variable de entorno obligatoria."""


def _valor(nombre):
    load_dotenv(RUTA_ENV, override=False)
    return os.environ.get(nombre)


def _estado(nombre):
    return ESTADO_CONFIGURADO if _valor(nombre) else ESTADO_SIN_CLAVE


def _exigir(nombre):
    clave = _valor(nombre)
    if not clave:
        raise ConfiguracionIncompleta(f"Falta la variable de entorno {nombre}.")
    return clave


def entorno():
    """Dato de configuración, no secreto: ENTORNO, o "desarrollo" si falta o está vacío."""
    return _valor("ENTORNO") or "desarrollo"


def estado_modelo():
    """Dice si hay clave del modelo, sin revelarla."""
    return _estado("CLAUDE_API_KEY")


def estado_embeddings():
    """Dice si hay clave de los embeddings, sin revelarla."""
    return _estado("GEMINI_API_KEY")


def clave_modelo():
    """Devuelve la clave del modelo solo cuando se necesita; sin ella falla diciendo cuál falta."""
    return _exigir("CLAUDE_API_KEY")


def clave_embeddings():
    """Devuelve la clave de los embeddings solo cuando se necesita; sin ella falla diciendo cuál falta."""
    return _exigir("GEMINI_API_KEY")
