"""Bloque 38: la interfaz minima muestra una pagina y reenvia la pregunta a la API sin inventar nada ni registrarla."""
import io
import json
import logging
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from interfaz import main as interfaz

RAIZ = Path(__file__).resolve().parents[2]
OK = json.dumps({"respuesta": "Hay que mitigar en 30 dias.", "fuentes": ["politica_parcheo.md"]}).encode()
INVALIDO = json.dumps(
    {"codigo": "entrada_invalida", "mensaje": "La peticion no cumple el formato esperado.", "campos": [{"campo": "pregunta", "problema": "corta"}]}
).encode()
PREGUNTA = {"pregunta": "Cual es el plazo para mitigar?"}


class Respuesta:
    def __init__(self, estado, cuerpo):
        self.status = estado
        self._cuerpo = cuerpo

    def read(self):
        return self._cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _api_falsa(monkeypatch, respuesta=None, error=None):
    llamadas = []

    def falso(peticion, timeout=None):
        llamadas.append((peticion, timeout))
        if error is not None:
            raise error
        return respuesta

    monkeypatch.setattr(urllib.request, "urlopen", falso)
    return llamadas


def _http_error(estado, cuerpo):
    return urllib.error.HTTPError("http://api:8000/consultas", estado, "x", {}, io.BytesIO(cuerpo))


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.delenv("API_URL", raising=False)
    return TestClient(interfaz.app)


def test_la_direccion_de_la_api_es_el_nombre_del_servicio_y_se_puede_cambiar(monkeypatch):
    monkeypatch.delenv("API_URL", raising=False)
    assert interfaz.api_url() == "http://api:8000"
    monkeypatch.setenv("API_URL", "http://otra:9000")
    assert interfaz.api_url() == "http://otra:9000"


def test_la_pagina_envia_la_pregunta_por_post_y_no_por_la_url(cliente):
    r = cliente.get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "Preguntar" in r.text and 'method: "POST"' in r.text and "/preguntar" in r.text
    assert "?texto" not in r.text and "localhost" not in r.text


def test_salud_dice_a_que_api_apunta(cliente, monkeypatch):
    assert cliente.get("/salud").json() == {"estado": "ok", "api": "http://api:8000"}
    monkeypatch.setenv("API_URL", "http://otra:9000")
    assert cliente.get("/salud").json() == {"estado": "ok", "api": "http://otra:9000"}


def test_la_pregunta_llega_a_la_api_sin_cambios_y_la_respuesta_vuelve(cliente, monkeypatch):
    llamadas = _api_falsa(monkeypatch, Respuesta(200, OK))
    r = cliente.post("/preguntar", json=PREGUNTA)
    assert r.status_code == 200 and r.json() == json.loads(OK)
    peticion, espera = llamadas[0]
    assert peticion.full_url == "http://api:8000/consultas" and peticion.get_method() == "POST"
    assert json.loads(peticion.data) == PREGUNTA
    assert peticion.get_header("Content-type") == "application/json"
    assert espera == interfaz.TIMEOUT == 60


def test_el_cuerpo_se_reenvia_tal_cual_aunque_no_sea_json_valido(cliente, monkeypatch):
    llamadas = _api_falsa(monkeypatch, Respuesta(200, OK))
    cliente.post("/preguntar", content=b'{"pregunta": ', headers={"Content-Type": "application/json"})
    assert llamadas[0][0].data == b'{"pregunta": '


def test_la_api_usa_la_direccion_de_API_URL(cliente, monkeypatch):
    monkeypatch.setenv("API_URL", "http://otra:9000")
    llamadas = _api_falsa(monkeypatch, Respuesta(200, OK))
    cliente.post("/preguntar", json=PREGUNTA)
    assert llamadas[0][0].full_url == "http://otra:9000/consultas"


@pytest.mark.parametrize("estado", [422, 404, 405, 500])
def test_los_errores_de_la_api_pasan_con_su_estado_y_su_cuerpo(cliente, monkeypatch, estado):
    _api_falsa(monkeypatch, error=_http_error(estado, INVALIDO))
    r = cliente.post("/preguntar", json=PREGUNTA)
    assert r.status_code == estado and r.json() == json.loads(INVALIDO)


@pytest.mark.parametrize("error", [urllib.error.URLError("sin ruta"), TimeoutError("lenta"), ConnectionRefusedError("cerrado")])
def test_si_la_api_no_esta_responde_502_con_un_mensaje_claro(cliente, monkeypatch, error):
    _api_falsa(monkeypatch, error=error)
    r = cliente.post("/preguntar", json=PREGUNTA)
    assert r.status_code == 502
    assert r.json() == {"codigo": "api_no_disponible", "mensaje": "No se pudo contactar a la API."}


@pytest.mark.parametrize("como", ["exito", "error_http"])
def test_una_respuesta_que_no_es_json_se_declara_y_no_rompe(cliente, monkeypatch, como):
    if como == "exito":
        _api_falsa(monkeypatch, Respuesta(200, b"<html>no soy json</html>"))
    else:
        _api_falsa(monkeypatch, error=_http_error(500, b"Internal Server Error"))
    r = cliente.post("/preguntar", json=PREGUNTA)
    assert r.status_code == 502 and r.json()["codigo"] == "respuesta_invalida"
    assert "no soy json" not in r.text and "Internal Server" not in r.text


def test_la_pregunta_no_se_registra_en_ningun_lado(cliente, monkeypatch, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    _api_falsa(monkeypatch, Respuesta(200, OK))
    cliente.post("/preguntar", json={"pregunta": "PREGUNTA-UNICA-b38-77"})
    salida = capsys.readouterr()
    assert "PREGUNTA-UNICA-b38-77" not in caplog.text + salida.out + salida.err


def test_solo_se_expone_lo_previsto(cliente):
    rutas = {(m, r.path) for r in interfaz.app.routes if hasattr(r, "methods") for m in r.methods if m not in ("HEAD", "OPTIONS")}
    assert {("GET", "/"), ("GET", "/salud"), ("POST", "/preguntar")} <= rutas
    assert cliente.get("/preguntar").status_code == 405


def test_el_codigo_no_nombra_localhost_ni_lee_el_env():
    fuente = (RAIZ / "interfaz" / "main.py").read_text(encoding="utf-8")
    assert "localhost" not in fuente and "127.0.0.1" not in fuente
    assert "dotenv" not in fuente and "load_dotenv" not in fuente
