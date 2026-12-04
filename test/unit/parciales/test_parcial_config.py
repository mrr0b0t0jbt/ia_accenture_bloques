"""Componente configuracion: servicio.config con variables falsas y un .env inexistente en tmp_path."""
import pytest

from servicio import config

CLAVE_FALSA = "CANARIO-B39-clave-8d2e"


@pytest.fixture(autouse=True)
def entorno_aislado(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "RUTA_ENV", tmp_path / "no_existe.env")
    for nombre in ("ENTORNO", "CLAUDE_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(nombre, raising=False)


def test_el_entorno_vale_desarrollo_si_falta(monkeypatch):
    assert config.entorno() == "desarrollo"
    monkeypatch.setenv("ENTORNO", "produccion")
    assert config.entorno() == "produccion"


def test_el_estado_dice_si_hay_clave_sin_revelarla(monkeypatch):
    assert config.estado_modelo() == config.ESTADO_SIN_CLAVE
    monkeypatch.setenv("CLAUDE_API_KEY", CLAVE_FALSA)
    assert config.estado_modelo() == config.ESTADO_CONFIGURADO
    assert CLAVE_FALSA not in config.estado_modelo()


def test_pedir_la_clave_sin_ella_falla_nombrando_la_variable():
    with pytest.raises(config.ConfiguracionIncompleta) as info:
        config.clave_modelo()
    assert "CLAUDE_API_KEY" in str(info.value)


def test_pedir_la_clave_con_ella_la_devuelve(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", CLAVE_FALSA)
    assert config.clave_embeddings() == CLAVE_FALSA


def test_una_clave_vacia_cuenta_como_ausente(monkeypatch):
    monkeypatch.setenv("CLAUDE_API_KEY", "")
    assert config.estado_modelo() == config.ESTADO_SIN_CLAVE
    with pytest.raises(config.ConfiguracionIncompleta):
        config.clave_modelo()


def test_contrato_el_estado_es_uno_de_dos_textos_y_el_error_no_trae_valores(monkeypatch):
    assert config.estado_embeddings() in (config.ESTADO_CONFIGURADO, config.ESTADO_SIN_CLAVE)
    monkeypatch.setenv("ENTORNO", CLAVE_FALSA)
    with pytest.raises(config.ConfiguracionIncompleta) as info:
        config.clave_embeddings()
    assert CLAVE_FALSA not in str(info.value)
