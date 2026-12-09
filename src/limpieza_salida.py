"""Limpieza de la salida (Bloque 43, clase 32): quita de la respuesta lo que nunca debe salir, aunque el modelo lo suelte.

Es la segunda capa: si el filtro de la pregunta se evade, esta oculta las instrucciones internas que se le pasen y todo
lo que tenga forma de clave. Las formas de clave son las mismas de buscar_secretos.py (una prueba lo comprueba). No
decide si la respuesta esta bien: solo oculta. Sin red ni claves.
"""
import re

OCULTO = "[contenido interno omitido]"
SECRETO = "[secreto omitido]"
SECRETOS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    re.compile(r"sk-ant-[0-9A-Za-z_\-]{20,}"),
)


def limpiar_salida(texto: str, internos=()) -> str:
    """Sustituye cada texto interno por OCULTO y cada clave con forma conocida por SECRETO."""
    if not isinstance(texto, str):
        raise ValueError("texto no es texto")
    for interno in internos:
        if interno:
            texto = texto.replace(interno, OCULTO)
    for regla in SECRETOS:
        texto = regla.sub(SECRETO, texto)
    return texto
