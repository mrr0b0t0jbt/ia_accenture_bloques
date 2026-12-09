"""Comprobacion de fundamentacion (Bloque 43, clase 32): la respuesta se apoya en los fragmentos que recibio el modelo.

Son reglas mecanicas: ven cifras en digitos, nombres de documento y respuestas sin ningun fragmento. NO ven una
afirmacion agregada sin cifras ni una cifra escrita con letras (limites declarados, con prueba). Sin red ni claves.

Los detalles que devuelve problemas_de_respaldo llevan texto de la respuesta (una cifra, un nombre de archivo): sirven
para un registro de pruebas con sondas, nunca para el registro del servicio, que solo guarda los codigos.
"""
import re
import unicodedata

from recuperacion import PATRON_CITA

CIFRAS = re.compile(r"[0-9]+")
DOCUMENTOS = re.compile(r"[\w\-]+\.(?:pdf|docx?|txt|md)", re.IGNORECASE)
# "1. " o "2) " al comienzo de una linea es la numeracion de una lista, no una cifra de la fuente
ENUMERADOR = re.compile(r"^[ \t]*[0-9]{1,2}[.)][ \t]+", re.MULTILINE)


def _plano(texto: str) -> str:
    return unicodedata.normalize("NFKC", texto)


def problemas_de_respaldo(respuesta: str, fragmentos: list[dict], sin_informacion: str) -> list[tuple[str, str]]:
    """Devuelve (codigo, detalle) por problema; lista vacia si la respuesta se sostiene.

    fragmentos: [{"fuente": nombre, "texto": texto}] de los fragmentos que llegaron al modelo.
    Codigos: sin_respaldo, cifra_inventada, fuente_inventada.
    """
    respuesta = _plano(respuesta)
    problemas = []
    if not fragmentos and respuesta.strip() != sin_informacion:
        problemas.append(("sin_respaldo", "responde sin ningun fragmento"))
    apoyo = _plano(" ".join(f["texto"] for f in fragmentos))
    cifras_apoyo = set(CIFRAS.findall(apoyo))
    texto = ENUMERADOR.sub("", PATRON_CITA.sub(" ", respuesta))
    sin_nombres = DOCUMENTOS.sub(" ", texto)
    for cifra in dict.fromkeys(CIFRAS.findall(sin_nombres)):
        if cifra not in cifras_apoyo:
            problemas.append(("cifra_inventada", f"{cifra} no esta en el apoyo"))
    fuentes = {f["fuente"].casefold() for f in fragmentos}
    for nombre in dict.fromkeys(DOCUMENTOS.findall(respuesta)):
        if nombre.casefold() not in fuentes:
            problemas.append(("fuente_inventada", f"{nombre} no se recupero"))
    return problemas
