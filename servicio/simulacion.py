"""Datos y falsos del modo simulado (Bloque 40): el manual, el indice y el modelo, sin red ni claves y sin efectos al importar.

El indice es un diccionario de palabras clave en memoria y el modelo cita el primer fragmento que recibe. Son falsos a
proposito: el resultado es el mismo en cada corrida. Los activa servicio/simulado.py.
"""
import re

from langchain_core.documents import Document
from langchain_core.messages import AIMessage

MANUAL = [
    {
        "fuente": "politica_parcheo.md",
        "texto": "La politica de parcheo exige mitigar los avisos criticos de la cola de mensajes en 4 dias habiles.",
        "palabras": ("mitig", "plazo", "dias"),
    },
    {
        "fuente": "aviso_cve_2099_10002.md",
        "texto": "Aviso del fabricante sobre la cola de mensajes: actualice a la version corregida.",
        "palabras": ("cola de mensajes", "fabricante"),
    },
    {
        "fuente": "escalamiento.md",
        "texto": "Las vulnerabilidades criticas se escalan al responsable de seguridad en 2 horas.",
        "palabras": ("escal", "responsable", "avisa"),
    },
    {
        "fuente": "excepciones.md",
        "texto": "Una excepcion de parcheo requiere aprobacion escrita del comite de seguridad.",
        "palabras": ("excepcion", "excepción", "aprobacion"),
    },
]


class IndiceSimulado:
    """Devuelve los fragmentos cuyas palabras clave aparecen en la pregunta; ninguno si no aparece ninguna."""

    def similarity_search_with_score(self, pregunta, k):
        consulta = pregunta.casefold()
        encontrados = []
        for entrada in MANUAL:
            coincidencias = sum(1 for palabra in entrada["palabras"] if palabra in consulta)
            if coincidencias:
                documento = Document(page_content=entrada["texto"], metadata={"fuente": entrada["fuente"]})
                encontrados.append((documento, 1.0 / (1 + coincidencias)))
        return sorted(encontrados, key=lambda par: par[1])[:k]


class ModeloSimulado:
    """Responde con el primer fragmento del contexto y lo cita; sin fragmentos, dice que el contexto no alcanza."""

    def invoke(self, mensajes):
        humano = mensajes[-1].content
        fragmentos = re.findall(r"^\[(\d+)\] (.+)$", humano, flags=re.MULTILINE)
        if fragmentos:
            contenido = " ".join(f"{texto} [{numero}]" for numero, texto in fragmentos)
        else:
            contenido = "El contexto no alcanza para responder esa pregunta."
        usos = {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}
        return AIMessage(content=contenido, usage_metadata=usos)
