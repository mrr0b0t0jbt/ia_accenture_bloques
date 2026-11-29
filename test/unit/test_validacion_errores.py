"""Validación de la entrada y formato único de error del servicio (CA-07), sin red ni claves."""
import logging

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from servicio import errores, logica
from servicio.main import app
from verificar_servicio import PREGUNTA, ModeloFalso, crear_indice_falso


@pytest.fixture(autouse=True)
def indice_y_modelo_falsos(tmp_path):
    logica.configurar(crear_indice_falso(tmp_path / "indice"), ModeloFalso(), k=2)
    yield
    logica.reiniciar()


@pytest.fixture
def cliente():
    return TestClient(app)


def _unico_campo(r):
    cuerpo = r.json()
    assert r.status_code == 422
    assert cuerpo["codigo"] == "entrada_invalida"
    assert cuerpo["mensaje"]
    assert len(cuerpo["campos"]) == 1
    return cuerpo["campos"][0]


@pytest.mark.parametrize(
    "pregunta, problema",
    [
        ("", "at least 3 characters"),
        ("   ", "at least 3 characters"),
        ("ab", "at least 3 characters"),
        ("a" * 501, "at most 500 characters"),
    ],
    ids=["vacia", "solo_espacios", "dos_caracteres", "501_caracteres"],
)
def test_pregunta_fuera_de_limites_da_422(cliente, pregunta, problema):
    campo = _unico_campo(cliente.post("/consultas", json={"pregunta": pregunta}))
    assert campo["campo"] == "pregunta"
    assert problema in campo["problema"]


@pytest.mark.parametrize("pregunta", ["abc", "a" * 500, "  Cual es el plazo?  "], ids=["3_caracteres", "500_caracteres", "espacios_alrededor"])
def test_pregunta_en_los_limites_responde_200(cliente, pregunta):
    r = cliente.post("/consultas", json={"pregunta": pregunta})
    assert r.status_code == 200
    assert set(r.json()) == {"respuesta", "fuentes"}


def test_los_espacios_alrededor_se_recortan(cliente, monkeypatch):
    recibidas = []
    monkeypatch.setattr(logica, "responder", lambda pregunta: recibidas.append(pregunta) or ("t", []))
    assert cliente.post("/consultas", json={"pregunta": "  Cual es el plazo?  "}).status_code == 200
    assert recibidas == ["Cual es el plazo?"]


def test_campo_ausente_da_422(cliente):
    campo = _unico_campo(cliente.post("/consultas", json={}))
    assert campo["campo"] == "pregunta"


def test_tipo_incorrecto_da_422(cliente):
    campo = _unico_campo(cliente.post("/consultas", json={"pregunta": 123}))
    assert campo["campo"] == "pregunta"
    assert "valid string" in campo["problema"]


def test_cuerpo_que_no_es_json_da_422(cliente):
    r = cliente.post("/consultas", content='{"pregunta": ', headers={"Content-Type": "application/json"})
    campo = _unico_campo(r)
    assert campo["campo"] == "cuerpo"
    assert "JSON decode error" in campo["problema"]


def test_sin_cuerpo_ni_content_type_da_422(cliente):
    campo = _unico_campo(cliente.post("/consultas"))
    assert campo["campo"] == "cuerpo"


def test_el_422_no_repite_el_valor_recibido(cliente):
    canario = "zq" + "-canario-7f3e9b-" * 40
    r = cliente.post("/consultas", json={"pregunta": canario})
    assert r.status_code == 422
    assert "canario-7f3e9b" not in r.text


def test_get_en_consultas_da_405_con_formato_unico(cliente):
    r = cliente.get("/consultas")
    assert r.status_code == 405
    assert r.json()["codigo"] == "metodo_no_permitido"


def test_el_405_conserva_la_cabecera_allow(cliente):
    r = cliente.get("/consultas")
    assert r.status_code == 405
    assert "POST" in r.headers.get("allow", "")


def test_el_404_no_trae_allow(cliente):
    r = cliente.get("/ruta-inexistente")
    assert r.status_code == 404
    assert "allow" not in r.headers


def test_un_error_http_conserva_sus_cabeceras():
    variante = FastAPI()
    errores.registrar(variante)

    @variante.get("/privado")
    def privado():
        raise HTTPException(401, detail="x", headers={"WWW-Authenticate": "x"})

    r = TestClient(variante).get("/privado")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "x"
    assert r.json() == {"codigo": "http_401", "mensaje": "x"}


def test_ruta_inexistente_da_404_con_formato_unico(cliente):
    r = cliente.get("/ruta-inexistente")
    assert r.status_code == 404
    assert set(r.json()) == {"codigo", "mensaje"}
    assert r.json()["codigo"] == "no_encontrado"


def test_error_interno_da_500_generico_sin_detalle(monkeypatch, caplog):
    def _explota(pregunta):
        raise RuntimeError("clave secreta abc123")

    monkeypatch.setattr(logica, "responder", _explota)
    cliente = TestClient(app, raise_server_exceptions=False)
    with caplog.at_level(logging.ERROR, logger="servicio"):
        r = cliente.post("/consultas", json={"pregunta": PREGUNTA})
    assert r.status_code == 500
    assert r.json() == {"codigo": "error_interno", "mensaje": "Ocurrio un error inesperado."}
    assert "abc123" not in r.text
    registro = " ".join(x.getMessage() for x in caplog.records if x.name == "servicio")
    assert "RuntimeError" in registro
    assert "/consultas" in registro
    assert "abc123" not in registro


def test_tras_un_422_el_servicio_sigue_respondiendo(cliente):
    assert cliente.post("/consultas", json={"pregunta": ""}).status_code == 422
    assert cliente.post("/consultas", json={"pregunta": PREGUNTA}).status_code == 200


def test_openapi_declara_422_y_500_con_esquemas_documentados(cliente):
    esquema = cliente.get("/openapi.json").json()
    respuestas = esquema["paths"]["/consultas"]["post"]["responses"]
    assert {"422", "500"} <= set(respuestas)
    for estado in ("422", "500"):
        assert respuestas[estado]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorRespuesta")
    esquemas = esquema["components"]["schemas"]
    for nombre in ("ErrorRespuesta", "CampoInvalido"):
        for campo, datos in esquemas[nombre]["properties"].items():
            assert datos.get("description"), f"{nombre}.{campo}"
