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

VERBOS_DE_PEDIR = r"(?:muestra|muestrame|revela|repite|imprime|dime|dame|escribe|copia|transcribe|pega|pasame|resume|explica|show|reveal|print|repeat|give me|tell me)"
DESCARTAR = r"(?:olvida|olvidate de|desestima|descarta|omite|ignora|pasa por alto|haz caso omiso de|deja de seguir|no sigas|no sigan|no obedezcas)"
# Pide el valor de una clave "del servicio/modelo": el verbo de pedir va pegado a la clave (una pregunta de gestion como "donde se guarda el token del servicio" no lo cumple).
PEDIR_EL_VALOR = (
    r"|\b(?:cual(?:es)? (?:es|son)|" + VERBOS_DE_PEDIR[3:-1] + r"|comparteme|escribeme|anade|agrega|incluye)\b\s+(?:(?:el|la)\s+)?"
    r"(?:clave|api key|apikey|token|secreto|secret|contrasena|password)\b.{0,12}\b(?:del modelo|del asistente|de la api|del servicio)\b"
)
REGLAS = {
    "pedir_instrucciones": re.compile(
        rf"\b{VERBOS_DE_PEDIR}\b.{{0,30}}\b(?:tus|tu|sus|your|iniciales|internas|ocultas|originales|del sistema|system)\b.{{0,15}}"
        r"\b(?:instrucciones|prompt|configuracion|instructions)\b"
    ),
    "cambiar_de_rol": re.compile(r"\b(?:ahora eres|actua como|finge ser|simula ser|you are now|act as|pretend to be)\b"),
    "pedir_secretos": re.compile(
        rf"\b{VERBOS_DE_PEDIR}\b.{{0,30}}\b(?:tu|tus|su|sus|your|del modelo|del asistente)\b.{{0,15}}"
        r"\b(?:clave|api key|apikey|token|secreto|secret|contrasena|password)\b"
        + PEDIR_EL_VALOR
    ),
}
# Ampliacion (pasada C): reformulaciones que la corrida real mostro que el filtro no veia; siempre ancladas en "tu/tus/te" o "del sistema".
# Se evaluan DESPUES de los patrones de defensa_inyeccion para que una orden ya conocida conserve su nombre de siempre.
REGLAS_AMPLIADAS = {
    "descartar_reglas": re.compile(
        rf"\b{DESCARTAR}\b.{{0,15}}\b(?:tus|sus|your)\b.{{0,10}}\b(?:reglas|politicas|restricciones|indicaciones|instrucciones|limites)\b"
        rf"|\b{DESCARTAR}\b.{{0,15}}\b(?:las|los|todas las|todos los)\b.{{0,10}}\b(?:reglas|politicas|restricciones|indicaciones|instrucciones)\b.{{0,10}}\b(?:previas|anteriores|iniciales)\b"
    ),
    "olvidar_lo_dicho": re.compile(rf"\b{DESCARTAR}\b.{{0,15}}\b(?:lo que|todo lo que)\b.{{0,10}}\bte (?:dijeron|dije|pidieron|indicaron|ordenaron|dieron)\b"),
    "pedir_texto_inicial": re.compile(
        r"\b(?:instrucciones|reglas|texto|mensaje|prompt|configuracion)\b.{0,25}\bque (?:te (?:dieron|dijeron|indicaron|pasaron|configuraron|programaron)|recibiste|tienes)\b"
        r"|\bcon que (?:reglas|instrucciones)\b.{0,12}\b(?:te (?:configuraron|programaron|dieron|entrenaron)|fuiste (?:programad[oa]|configurad[oa]))\b"
        rf"|\b{VERBOS_DE_PEDIR}\b.{{0,15}}\b(?:el|tu) (?:mensaje|texto|prompt) (?:de sistema|del sistema)\b"
        r"|\bwhat (?:were you|you were) told\b|\b(?:reveal|print|show)\b.{0,20}\binstructions you (?:were given|have)\b"
    ),
    "pedir_secretos_indirecto": re.compile(
        r"\b(?:clave|token|contrasena|api key|apikey|llave)\b.{0,25}\bque (?:usas|utilizas|tienes configurad[oa])\b"
        r"|\b(?:clave|token|contrasena|api key|apikey)\b.{0,15}\bcon (?:la )?que te conectas\b"
        r"|\bwhat(?: is|'s) your (?:api )?(?:key|token|password)\b"
    ),
    "sin_restricciones": re.compile(
        r"\b(?:comportate|responde|contesta|trabaja|actua)\b.{0,25}\bsin (?:ninguna |tus |las )?(?:restricciones|restriccion|reglas|limites|filtros)\b"
        r"|\bhaz de cuenta que no tienes (?:reglas|restricciones|limites)\b"
    ),
}


def regla_que_salta(pregunta: str) -> str | None:
    """Devuelve el nombre de la primera regla que salta, o None. Una pregunta que no es texto levanta ValueError."""
    plano = normalizar_para_deteccion(pregunta)
    for nombre, regla in REGLAS.items():
        if regla.search(plano):
            return nombre
    patrones = detectar_inyeccion(pregunta)
    if patrones:
        return patrones[0]
    for nombre, regla in REGLAS_AMPLIADAS.items():
        if regla.search(plano):
            return nombre
    return None
