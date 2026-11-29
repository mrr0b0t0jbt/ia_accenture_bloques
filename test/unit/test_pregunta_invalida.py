"""La pregunta invalida que llega a la logica sin pasar por Consulta: excepcion propia y 422 (sin red ni claves)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import recuperacion
from servicio import errores, logica
from servicio.esquemas import Consulta
from verificar_servicio import ModeloFalso, crear_indice_falso


@pytest.fixture(autouse=True)
def indice_y_modelo_falsos(tmp_path):
    logica.configurar(crear_indice_falso(tmp_path / "indice"), ModeloFalso(), k=2)
    yield
    logica.reiniciar()


@pytest.fixture
def cliente_sin_consulta():
    """Endpoint de prueba que llama a logica.responder sin el Field de Consulta (el caso del bug)."""
    app = FastAPI()
    errores.registrar(app)

    @app.get("/x")
    def x(q: str = ""):
        return logica.responder(q)

    @app.get("/k")
    def k():
        raise ValueError("no es la pregunta")

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("pregunta", ["", "   ", "a" * (recuperacion.MAX_LONGITUD_PREGUNTA + 1)])
def test_responder_con_pregunta_invalida_lanza_pregunta_invalida(pregunta):
    with pytest.raises(recuperacion.PreguntaInvalida):
        logica.responder(pregunta)


def test_pregunta_invalida_sigue_siendo_value_error():
    assert issubclass(recuperacion.PreguntaInvalida, ValueError)


def test_pregunta_en_el_limite_exacto_se_responde():
    texto, _ = logica.responder("a" * recuperacion.MAX_LONGITUD_PREGUNTA)
    assert texto


def test_k_invalido_sigue_siendo_value_error_y_no_pregunta_invalida(tmp_path):
    vectorstore = crear_indice_falso(tmp_path / "otro")
    with pytest.raises(ValueError) as info:
        recuperacion.recuperar(vectorstore, "pregunta valida", k=0)
    assert not isinstance(info.value, recuperacion.PreguntaInvalida)


@pytest.mark.parametrize("q", ["", "   ", "a" * (recuperacion.MAX_LONGITUD_PREGUNTA + 1)])
def test_http_sin_field_responde_422_con_el_formato_unico(cliente_sin_consulta, q):
    r = cliente_sin_consulta.get("/x", params={"q": q})
    cuerpo = r.json()
    assert r.status_code == 422
    assert cuerpo["codigo"] == "entrada_invalida"
    assert cuerpo["campos"][0]["campo"] == "pregunta"
    assert cuerpo["campos"][0]["problema"]
    assert q not in cuerpo["campos"][0]["problema"] or q.strip() == ""


def test_un_value_error_cualquiera_sigue_dando_500(cliente_sin_consulta):
    r = cliente_sin_consulta.get("/k")
    assert r.status_code == 500
    assert r.json() == {"codigo": "error_interno", "mensaje": "Ocurrio un error inesperado."}


def test_el_maximo_de_consulta_es_el_de_recuperacion():
    campo = Consulta.model_fields["pregunta"]
    maximos = [m.max_length for m in campo.metadata if hasattr(m, "max_length")]
    assert maximos == [recuperacion.MAX_LONGITUD_PREGUNTA]
    assert str(recuperacion.MAX_LONGITUD_PREGUNTA) in campo.description
