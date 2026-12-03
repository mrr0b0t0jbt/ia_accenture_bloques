"""Bloque 38: la configuración se lee del entorno solo cuando se pide, y /salud informa sin revelar ninguna clave."""
import importlib
import os

import pytest
from fastapi.testclient import TestClient

from servicio import config
from servicio.main import app

CANARIO_MODELO = "CANARIO-B38-modelo-5e1c"
CANARIO_EMBEDDINGS = "CANARIO-B38-embeddings-9a7d"


def _escribir_env(monkeypatch, tmp_path, texto):
    ruta = tmp_path / ".env"
    ruta.write_text(texto, encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_ENV", ruta)


class EntornoQueExplota(dict):
    def get(self, *args, **kwargs):
        raise AssertionError("se leyo el entorno al importar el modulo")

    __getitem__ = get
    __contains__ = get


def test_importar_config_no_lee_el_entorno(monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(os, "environ", EntornoQueExplota())
        importlib.reload(config)
    importlib.reload(config)


def test_la_ruta_del_env_es_la_raiz_del_repositorio():
    nuevo = importlib.reload(config)
    assert nuevo.RUTA_ENV.name == ".env"
    assert (nuevo.RUTA_ENV.parent / "servicio" / "config.py").exists()


def test_sin_variables_el_entorno_es_desarrollo_y_no_hay_claves():
    assert config.entorno() == "desarrollo"
    assert config.estado_modelo() == "sin clave"
    assert config.estado_embeddings() == "sin clave"


def test_el_entorno_toma_el_valor_definido(monkeypatch):
    monkeypatch.setenv("ENTORNO", "produccion")
    assert config.entorno() == "produccion"


def test_el_entorno_vacio_vale_desarrollo(monkeypatch):
    monkeypatch.setenv("ENTORNO", "")
    assert config.entorno() == "desarrollo"


@pytest.mark.parametrize(
    "variable, estado",
    [("CLAUDE_API_KEY", config.estado_modelo), ("GEMINI_API_KEY", config.estado_embeddings)],
)
def test_el_estado_depende_solo_de_su_clave(monkeypatch, variable, estado):
    assert estado() == "sin clave"
    monkeypatch.setenv(variable, "CANARIO-B38-x")
    assert estado() == "configurado"
    monkeypatch.setenv(variable, "")
    assert estado() == "sin clave"


def test_cada_estado_mira_su_propia_variable(monkeypatch):
    monkeypatch.setenv("CLAUDE_API_KEY", CANARIO_MODELO)
    assert (config.estado_modelo(), config.estado_embeddings()) == ("configurado", "sin clave")
    monkeypatch.delenv("CLAUDE_API_KEY")
    monkeypatch.setenv("GEMINI_API_KEY", CANARIO_EMBEDDINGS)
    assert (config.estado_modelo(), config.estado_embeddings()) == ("sin clave", "configurado")


def test_los_estados_nunca_contienen_la_clave(monkeypatch):
    monkeypatch.setenv("CLAUDE_API_KEY", CANARIO_MODELO)
    monkeypatch.setenv("GEMINI_API_KEY", CANARIO_EMBEDDINGS)
    for texto in (config.estado_modelo(), config.estado_embeddings(), config.entorno()):
        assert "CANARIO" not in texto


@pytest.mark.parametrize(
    "funcion, variable, canario",
    [
        (config.clave_modelo, "CLAUDE_API_KEY", CANARIO_MODELO),
        (config.clave_embeddings, "GEMINI_API_KEY", CANARIO_EMBEDDINGS),
    ],
)
def test_la_clave_se_entrega_solo_si_existe(monkeypatch, funcion, variable, canario):
    monkeypatch.setenv(variable, canario)
    assert funcion() == canario


@pytest.mark.parametrize(
    "funcion, variable, otra",
    [
        (config.clave_modelo, "CLAUDE_API_KEY", "GEMINI_API_KEY"),
        (config.clave_embeddings, "GEMINI_API_KEY", "CLAUDE_API_KEY"),
    ],
)
@pytest.mark.parametrize("valor", [None, ""])
def test_sin_la_clave_falla_diciendo_cual_falta(monkeypatch, funcion, variable, otra, valor):
    monkeypatch.setenv(otra, "CANARIO-B38-otra")
    if valor is not None:
        monkeypatch.setenv(variable, valor)
    with pytest.raises(config.ConfiguracionIncompleta) as info:
        funcion()
    assert info.value.args == (f"Falta la variable de entorno {variable}.",)


def test_configuracion_incompleta_es_una_excepcion_propia():
    assert issubclass(config.ConfiguracionIncompleta, Exception)
    assert not issubclass(config.ConfiguracionIncompleta, ValueError)


def test_las_variables_pueden_venir_del_archivo_env(monkeypatch, tmp_path):
    _escribir_env(
        monkeypatch,
        tmp_path,
        f"CLAUDE_API_KEY={CANARIO_MODELO}\nGEMINI_API_KEY={CANARIO_EMBEDDINGS}\nENTORNO=produccion\n",
    )
    assert config.entorno() == "produccion"
    assert config.clave_modelo() == CANARIO_MODELO
    assert config.clave_embeddings() == CANARIO_EMBEDDINGS


def test_una_variable_ya_definida_manda_sobre_el_archivo_env(monkeypatch, tmp_path):
    _escribir_env(monkeypatch, tmp_path, "ENTORNO=produccion\nCLAUDE_API_KEY=CANARIO-B38-del-archivo\n")
    monkeypatch.setenv("ENTORNO", "desarrollo")
    monkeypatch.setenv("CLAUDE_API_KEY", CANARIO_MODELO)
    assert config.entorno() == "desarrollo"
    assert config.clave_modelo() == CANARIO_MODELO


def test_sin_archivo_env_no_falla(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "RUTA_ENV", tmp_path / "no_existe" / ".env")
    assert config.entorno() == "desarrollo"
    assert config.estado_modelo() == "sin clave"


@pytest.fixture
def cliente():
    return TestClient(app)


def test_salud_sin_claves(cliente):
    r = cliente.get("/salud")
    assert r.status_code == 200
    assert r.json() == {"estado": "ok", "entorno": "desarrollo", "modelo": "sin clave", "embeddings": "sin clave"}


def test_salud_con_claves_dice_configurado_y_nunca_las_muestra(monkeypatch, cliente):
    monkeypatch.setenv("CLAUDE_API_KEY", CANARIO_MODELO)
    monkeypatch.setenv("GEMINI_API_KEY", CANARIO_EMBEDDINGS)
    monkeypatch.setenv("ENTORNO", "produccion")
    r = cliente.get("/salud")
    assert r.json() == {"estado": "ok", "entorno": "produccion", "modelo": "configurado", "embeddings": "configurado"}
    assert "CANARIO" not in r.text


def test_salud_con_una_sola_clave(monkeypatch, cliente):
    monkeypatch.setenv("GEMINI_API_KEY", CANARIO_EMBEDDINGS)
    r = cliente.get("/salud")
    assert (r.json()["modelo"], r.json()["embeddings"]) == ("sin clave", "configurado")
    assert "CANARIO" not in r.text


def test_salud_lee_el_archivo_env_en_desarrollo(monkeypatch, tmp_path, cliente):
    _escribir_env(monkeypatch, tmp_path, f"CLAUDE_API_KEY={CANARIO_MODELO}\n")
    r = cliente.get("/salud")
    assert r.json()["modelo"] == "configurado"
    assert "CANARIO" not in r.text


def test_salud_sigue_respondiendo_ok_sin_ninguna_clave_aunque_el_servicio_no_tenga_modelo(cliente):
    assert cliente.get("/salud").json()["estado"] == "ok"
    assert cliente.get("/docs").status_code == 200
