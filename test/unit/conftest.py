import os
import socket

import pytest

RUTA_TRAZAS_REALES = "trazas/trazas_agente.jsonl"
RUTA_INDICE_REAL = "vectorstore"


RUTA_RESULTADOS_EVALUACION_REALES = "docs/resultados_evaluacion_recuperacion.json"
RUTA_REGISTROS_LATENCIA_REALES = "docs/registros_latencia_costo.jsonl"
RUTA_RESULTADOS_CLASIFICADOR_REALES = "docs/resultados_clasificador_router.json"


def _estado(ruta: str) -> tuple | None:
    """Devuelve (tamaño, mtime_ns) del archivo, o None si no existe."""
    if not os.path.exists(ruta):
        return None
    info = os.stat(ruta)
    return info.st_size, info.st_mtime_ns


def estado_de_los_resultados_de_evaluacion_reales() -> tuple | None:
    """Estado de docs/resultados_evaluacion_recuperacion.json respecto del directorio actual (None si no existe)."""
    return _estado(os.path.abspath(RUTA_RESULTADOS_EVALUACION_REALES))


def estado_de_las_trazas_reales() -> tuple | None:
    """Estado de trazas/trazas_agente.jsonl respecto del directorio actual (None si no existe)."""
    return _estado(os.path.abspath(RUTA_TRAZAS_REALES))


def estado_del_indice_real() -> int | None:
    """mtime_ns del directorio vectorstore respecto del directorio actual (None si no existe)."""
    ruta = os.path.abspath(RUTA_INDICE_REAL)
    return os.stat(ruta).st_mtime_ns if os.path.exists(ruta) else None


@pytest.fixture(autouse=True)
def _no_escribe_en_el_indice_real():
    """Falla la prueba que cree o modifique el directorio vectorstore respecto del directorio actual."""
    antes = estado_del_indice_real()
    yield
    if estado_del_indice_real() != antes:
        pytest.fail(f"La prueba escribió en {RUTA_INDICE_REAL}/: debe usar un directorio en tmp_path.")


@pytest.fixture(autouse=True)
def _no_escribe_en_los_resultados_de_evaluacion_reales():
    """Falla la prueba que cree o modifique docs/resultados_evaluacion_recuperacion.json respecto del directorio actual."""
    antes = estado_de_los_resultados_de_evaluacion_reales()
    yield
    if estado_de_los_resultados_de_evaluacion_reales() != antes:
        pytest.fail(f"La prueba escribió en {RUTA_RESULTADOS_EVALUACION_REALES}: debe pasar --salida en tmp_path.")


@pytest.fixture(autouse=True)
def _no_escribe_en_los_registros_de_latencia_reales():
    """Falla la prueba que cree o modifique docs/registros_latencia_costo.jsonl respecto del directorio actual."""
    antes = _estado(os.path.abspath(RUTA_REGISTROS_LATENCIA_REALES))
    yield
    if _estado(os.path.abspath(RUTA_REGISTROS_LATENCIA_REALES)) != antes:
        pytest.fail(f"La prueba escribió en {RUTA_REGISTROS_LATENCIA_REALES}: debe pasar --salida en tmp_path.")


@pytest.fixture(autouse=True)
def _no_escribe_en_los_resultados_del_clasificador_reales():
    """Falla la prueba que cree o modifique docs/resultados_clasificador_router.json respecto del directorio actual."""
    antes = _estado(os.path.abspath(RUTA_RESULTADOS_CLASIFICADOR_REALES))
    yield
    if _estado(os.path.abspath(RUTA_RESULTADOS_CLASIFICADOR_REALES)) != antes:
        pytest.fail(f"La prueba escribió en {RUTA_RESULTADOS_CLASIFICADOR_REALES}: debe pasar --salida en tmp_path.")


@pytest.fixture(autouse=True)
def _no_escribe_en_las_trazas_reales():
    """Falla la prueba que cree o modifique trazas/trazas_agente.jsonl respecto del directorio actual."""
    antes = estado_de_las_trazas_reales()
    yield
    if estado_de_las_trazas_reales() != antes:
        pytest.fail(f"La prueba escribió en {RUTA_TRAZAS_REALES}: debe usar --sin-trazas o una ruta en tmp_path.")


# L1: sexto guardian (el registro de prompts) y guarda de red (K-04 de Sirius)
RUTA_REGISTRO_PROMPTS_REAL = "docs/registro_prompts.jsonl"


def estado_del_registro_de_prompts_real() -> tuple | None:
    """Estado de docs/registro_prompts.jsonl respecto del directorio actual (None si no existe)."""
    return _estado(os.path.abspath(RUTA_REGISTRO_PROMPTS_REAL))


@pytest.fixture(autouse=True)
def _no_escribe_en_el_registro_de_prompts_real():
    """Falla la prueba que cree o modifique docs/registro_prompts.jsonl respecto del directorio actual."""
    antes = estado_del_registro_de_prompts_real()
    yield
    if estado_del_registro_de_prompts_real() != antes:
        pytest.fail(f"La prueba escribió en {RUTA_REGISTRO_PROMPTS_REAL}: debe pasar --registro en tmp_path.")


def _red_bloqueada(*_args, **_kwargs):
    raise RuntimeError("RED BLOQUEADA: ninguna prueba abre red; usa un doble con monkeypatch o un servidor falso en memoria.")


@pytest.fixture(autouse=True)
def _sin_red(monkeypatch):
    """Ninguna prueba abre una conexión ni resuelve nombres: si un doble falla, la prueba falla en vez de llamar a la API real."""
    monkeypatch.setattr(socket.socket, "connect", _red_bloqueada)
    monkeypatch.setattr(socket.socket, "connect_ex", _red_bloqueada)
    monkeypatch.setattr(socket, "create_connection", _red_bloqueada)
    monkeypatch.setattr(socket, "getaddrinfo", _red_bloqueada)
    monkeypatch.setattr(socket, "gethostbyname", _red_bloqueada)


# Bloque 38: la configuracion del servicio no lee el .env real ni las claves del entorno de quien corre la suite
VARIABLES_DE_CONFIGURACION = ("CLAUDE_API_KEY", "GEMINI_API_KEY", "ENTORNO")


@pytest.fixture(autouse=True)
def _sin_configuracion_real(monkeypatch, tmp_path):
    """config.RUTA_ENV apunta a un .env que no existe y las tres variables parten sin definir (setenv y luego delenv: monkeypatch las restaura aunque load_dotenv las defina).

    El nombre importa: pytest ordena los autouse por nombre y monkeypatch debe crearse DESPUES de los guardianes _no_escribe_* para que se deshaga ANTES que ellos (test_conftest_guardian cambia de directorio con monkeypatch.chdir)."""
    try:
        from servicio import config
    except ModuleNotFoundError as error:
        if error.name != "servicio":
            raise
        return  # test_guardianes copia este conftest a un directorio vacio, donde no existe el paquete servicio
    monkeypatch.setattr(config, "RUTA_ENV", tmp_path / "sin_env_real" / ".env")
    for nombre in VARIABLES_DE_CONFIGURACION:
        monkeypatch.setenv(nombre, "")
        monkeypatch.delenv(nombre)
