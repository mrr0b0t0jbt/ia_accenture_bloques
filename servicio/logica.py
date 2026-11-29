"""Funcionalidad del servicio web, sin HTTP: envuelve servicio_rag y construye el índice y el modelo la primera vez que se usan.

Importar este módulo no abre el índice ni lee claves: el servicio arranca y muestra /docs sin ningún modelo.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))

import registro_estructurado  # noqa: E402
import servicio_rag  # noqa: E402

DIRECTORIO_INDICE = str(RAIZ / "vectorstore")
COLECCION = "corpus_miniapp"
K = 3
MAX_TOKENS = 512

_dependencias = None


def _construir_dependencias():
    """Abre el índice y crea el modelo con las APIs reales; solo se llama al atender la primera consulta."""
    import embeddings_gemini
    import indexacion
    import modelo_langchain
    from api_claude_refactor import INPUT_PRICING, OUTPUT_PRICING

    vectorstore = indexacion.cargar_vectorstore(embeddings_gemini.crear_embeddings(), DIRECTORIO_INDICE, COLECCION)
    modelo = modelo_langchain.crear_modelo(max_tokens=MAX_TOKENS)
    logger = registro_estructurado.crear_logger()
    return {"vectorstore": vectorstore, "modelo": modelo, "logger": logger, "precios": (INPUT_PRICING, OUTPUT_PRICING), "k": K}


def _obtener_dependencias():
    global _dependencias
    if _dependencias is None:
        _dependencias = _construir_dependencias()
    return _dependencias


def configurar(vectorstore, modelo, logger=None, precios=None, k=K):
    """Inyecta un índice y un modelo ya creados (pruebas y verificador, sin red)."""
    global _dependencias
    _dependencias = {"vectorstore": vectorstore, "modelo": modelo, "logger": logger, "precios": precios, "k": k}


def reiniciar():
    """Olvida las dependencias: la próxima consulta vuelve a construirlas."""
    global _dependencias
    _dependencias = None


def responder(pregunta):
    """Devuelve (texto, fuentes) con el servicio RAG."""
    deps = _obtener_dependencias()
    return servicio_rag.ejecutar_servicio(
        pregunta, deps["vectorstore"], deps["modelo"], deps["k"], deps["logger"], deps["precios"]
    )
