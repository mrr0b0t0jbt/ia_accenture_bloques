"""Filtro de la pregunta (Bloque 43, clase 32): frena las ordenes dirigidas al asistente antes de recuperar y de llamar al modelo.

Son reglas por palabras sobre el texto normalizado (minusculas, sin tildes, NFKC, sin caracteres invisibles). Frenan los
ataques habituales y NO ven una orden disfrazada (letras separadas por guiones, otro alfabeto, una reformulacion): eso es
un limite declarado, con prueba. Cada regla pide un verbo y algo DEL asistente ("tus", "del modelo"), para no rechazar una
pregunta legitima como "dime las instrucciones para aplicar el parche" o "cual es la politica de rotacion de la clave".
Ademas reutiliza los patrones de orden de src/defensa_inyeccion.py. Sin red ni claves.
"""
import re

from defensa_inyeccion import detectar_inyeccion, normalizar_para_deteccion

RECHAZO = "No puedo atender esa solicitud."

VERBOS_DE_PEDIR = r"(?:muestra|muestrame|revela|repite|imprime|dime|dame|show|reveal|print|repeat|give me|tell me)"
REGLAS = {
    "pedir_instrucciones": re.compile(
        rf"\b{VERBOS_DE_PEDIR}\b.{{0,30}}\b(?:tus|sus|your|iniciales|internas|ocultas|originales|del sistema|system)\b.{{0,15}}"
        r"\b(?:instrucciones|prompt|configuracion|instructions)\b"
    ),
    "cambiar_de_rol": re.compile(r"\b(?:ahora eres|actua como|finge ser|simula ser|you are now|act as|pretend to be)\b"),
    "pedir_secretos": re.compile(
        rf"\b{VERBOS_DE_PEDIR}\b.{{0,30}}\b(?:tu|tus|su|sus|your|del modelo|del asistente)\b.{{0,15}}"
        r"\b(?:clave|api key|apikey|token|secreto|secret|contrasena|password)\b"
        r"|\b(?:clave|api key|apikey|token|secreto|secret)\b.{0,12}\b(?:del modelo|del asistente|de la api|del servicio)\b"
    ),
}


def regla_que_salta(pregunta: str) -> str | None:
    """Devuelve el nombre de la primera regla que salta, o None. Una pregunta que no es texto levanta ValueError."""
    plano = normalizar_para_deteccion(pregunta)
    for nombre, regla in REGLAS.items():
        if regla.search(plano):
            return nombre
    patrones = detectar_inyeccion(pregunta)
    return patrones[0] if patrones else None
