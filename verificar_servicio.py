"""Verifica el servicio web contra los criterios de la ficha que ya puede comprobar (H1), sin red ni claves.

Usa el cliente de pruebas de FastAPI (sin servidor) y un índice y un modelo falsos inyectados en servicio.logica.
Comprobaciones (5): arranque sin claves (ARR-1), documentación (DOC-1, DOC-2), CA-01 y CA-07 (pregunta vacía) de la ficha.
CA-02 a CA-04 son de H2 (índice real): aún no se comprueban.

Cómo correrlo, desde la raíz del repositorio:

    python verificar_servicio.py
"""
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from servicio import logica
from servicio.main import app

PREGUNTA = "¿En cuánto tiempo hay que mitigar la vulnerabilidad de la cola de mensajes?"
TEXTOS = [
    ("La politica de parcheo exige mitigar los avisos criticos de la cola de mensajes en 4 dias habiles.", "politica_parcheo.md"),
    ("Aviso del fabricante sobre la cola de mensajes: actualice a la version corregida.", "aviso_cve_2099_10002.md"),
]

cliente = TestClient(app)
arranque_sin_dependencias = logica._dependencias is None


class ModeloFalso:
    """Modelo de LangChain falso: responde siempre lo mismo, citando el fragmento [1]."""

    def invoke(self, mensajes):
        from langchain_core.messages import AIMessage

        return AIMessage(
            content="Hay que mitigarla en 4 dias habiles [1].",
            usage_metadata={"input_tokens": 180, "output_tokens": 22, "total_tokens": 202},
        )


def crear_indice_falso(directorio):
    from langchain_chroma import Chroma
    from langchain_core.documents import Document
    from langchain_core.embeddings import DeterministicFakeEmbedding

    documentos = [Document(page_content=texto, metadata={"fuente": fuente}) for texto, fuente in TEXTOS]
    return Chroma.from_documents(
        documentos, DeterministicFakeEmbedding(size=64), collection_name="verificar_servicio", persist_directory=str(directorio)
    )


def esquema():
    return cliente.get("/openapi.json").json()


def arranca_sin_claves():
    r_salud = cliente.get("/salud")
    r_docs = cliente.get("/docs")
    ok = arranque_sin_dependencias and r_salud.status_code == 200 and r_docs.status_code == 200
    return ok, f"sin dependencias al importar: {arranque_sin_dependencias}, /salud {r_salud.status_code}, /docs {r_docs.status_code}"


def docs_navegables():
    r = cliente.get("/docs")
    if r.status_code != 200:
        return False, f"/docs responde {r.status_code}"
    rutas = sorted(esquema()["paths"])
    return True, f"rutas documentadas: {rutas}"


def campos_documentados():
    esquemas = esquema()["components"]["schemas"]
    sin = [
        f"{nombre}.{campo}"
        for nombre in ("Consulta", "Respuesta", "Salud")
        for campo, datos in esquemas[nombre]["properties"].items()
        if "description" not in datos
    ]
    if sin:
        return False, f"sin descripcion: {sin}"
    return True, "todos los campos tienen descripcion"


def ca_01():
    r = cliente.post("/consultas", json={"pregunta": PREGUNTA})
    ok = r.status_code == 200 and set(r.json()) == {"respuesta", "fuentes"}
    return ok, f"estado {r.status_code}, campos {sorted(r.json())}"


def ca_07():
    r = cliente.post("/consultas", json={"pregunta": ""})
    codigo = r.json().get("codigo")
    siguiente = cliente.post("/consultas", json={"pregunta": PREGUNTA}).status_code
    ok = r.status_code == 422 and codigo == "entrada_invalida" and siguiente == 200
    return ok, f"pregunta vacia: estado {r.status_code}, codigo {codigo}; consulta siguiente: estado {siguiente}"


COMPROBACIONES = [
    ("ARR-1", "arranca y muestra /docs sin claves", arranca_sin_claves),
    ("DOC-1", "documentacion en /docs", docs_navegables),
    ("DOC-2", "campos documentados", campos_documentados),
    ("CA-01", "respuesta con respuesta y fuentes", ca_01),
    ("CA-07", "pregunta vacia rechazada y el servicio sigue respondiendo", ca_07),
]


def ejecutar(comprobaciones):
    cumplidas = 0
    for id_, descripcion, prueba in comprobaciones:
        try:
            ok, evidencia = prueba()
        except Exception as error:
            ok = False
            evidencia = f"error: {type(error).__name__}"
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
    print(f"\n{cumplidas} de {len(comprobaciones)} comprobaciones cumplidas")
    return cumplidas == len(comprobaciones)


def main():
    with tempfile.TemporaryDirectory() as directorio:
        # ARR-1 usa lo medido al importar (antes de inyectar nada); CA-01 necesita el índice y el modelo falsos
        logica.configurar(crear_indice_falso(Path(directorio) / "indice"), ModeloFalso(), k=2)
        try:
            return 0 if ejecutar(COMPROBACIONES) else 1
        finally:
            logica.reiniciar()


if __name__ == "__main__":
    sys.exit(main())
