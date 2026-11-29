"""Tabla de casos de la API (casos.py) ejecutada desde dentro y con el cliente externo inyectado, sin sockets ni red."""
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

import cliente_externo
from casos import CASOS, ejecutar_caso
from lanzar_servicio_falso import configurar_falsos
from registrar_pruebas import verificar_cobertura
from servicio import errores, logica
from servicio.main import app
from verificar_servicio import PREGUNTA, ModeloFalso, crear_indice_falso

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def indice_y_modelo_falsos(tmp_path):
    logica.configurar(crear_indice_falso(tmp_path / "indice"), ModeloFalso(), k=2)
    yield
    logica.reiniciar()


from recuperacion import PreguntaInvalida  # noqa: E402


def _app_sin_min_length():
    """Variante del servicio con la validación rota a propósito: deja pasar preguntas vacías al endpoint."""

    class ConsultaSinMinimo(BaseModel):
        pregunta: str = Field(max_length=500)

    variante = FastAPI()
    errores.registrar(variante)
    variante.exception_handlers.pop(PreguntaInvalida)  # sin este manejador la pregunta invalida vuelve a dar 500

    @variante.get("/salud")
    def salud():
        return {"estado": "ok"}

    @variante.post("/consultas")
    def consultar(consulta: ConsultaSinMinimo):
        texto, fuentes = logica.responder(consulta.pregunta)
        return {"respuesta": texto, "fuentes": fuentes}

    return variante


@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_cada_caso_se_cumple_desde_dentro(caso):
    ok, estado, texto = ejecutar_caso(TestClient(app, raise_server_exceptions=False), caso)
    assert ok, f"{caso['id']}: estado {estado}, cuerpo {texto[:200]}"


def test_la_tabla_cumple_su_propia_cobertura():
    assert verificar_cobertura(CASOS) == []


def test_los_ids_son_unicos():
    ids = [c["id"] for c in CASOS]
    assert len(ids) == len(set(ids))


def test_la_tabla_detecta_la_validacion_rota():
    cliente = TestClient(_app_sin_min_length(), raise_server_exceptions=False)
    fallidos = {c["id"] for c in CASOS if not ejecutar_caso(cliente, c)[0]}
    assert fallidos == {"I-02", "I-03"}


def test_cliente_externo_con_todo_cumplido(capsys):
    assert cliente_externo.main("http://testserver", cliente=TestClient(app)) is True
    salida = capsys.readouterr().out
    assert "FALLA" not in salida
    assert "PASA  V-01 POST /consultas -> esperado 200, obtenido 200" in salida
    assert "PASA  I-07 GET /consultas -> esperado 405, obtenido 405" in salida
    assert f"{len(CASOS)} de {len(CASOS)} casos cumplidos" in salida


def test_cliente_externo_detecta_un_caso_roto(capsys):
    cliente = TestClient(_app_sin_min_length(), raise_server_exceptions=False)
    assert cliente_externo.main("http://testserver", cliente=cliente) is False
    salida = capsys.readouterr().out
    # sin min_length la pregunta vacia llega a servicio_rag, que la rechaza con ValueError: 500 generico
    assert "FALLA I-02 POST /consultas -> esperado 422, obtenido 500" in salida
    assert "PASA  I-04" in salida
    assert f"{len(CASOS) - 2} de {len(CASOS)} casos cumplidos" in salida


def test_cliente_externo_se_detiene_si_salud_no_responde_200(capsys):
    cliente = TestClient(FastAPI())
    assert cliente_externo.main("http://testserver", cliente=cliente) is False
    salida = capsys.readouterr().out
    assert "404" in salida
    assert "casos cumplidos" not in salida


def test_cliente_externo_sin_servicio_sale_con_mensaje_y_sin_traceback(monkeypatch, capsys):
    class ClienteSinServicio:
        def __init__(self, **opciones):
            pass

        def get(self, ruta):
            raise httpx2.ConnectError("conexion rechazada")

    monkeypatch.setattr(httpx2, "Client", ClienteSinServicio)
    monkeypatch.setattr(sys, "argv", ["cliente_externo.py", "http://127.0.0.1:9"])
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "cliente_externo.py"), run_name="__main__")
    # sys.exit con un texto: Python lo imprime en stderr y sale con codigo 1
    assert salida.value.code == "No se pudo conectar a http://127.0.0.1:9. Arranca el servicio."
    assert "Traceback" not in capsys.readouterr().err


@pytest.mark.parametrize(
    "estado, texto, ok_esperado",
    [(200, '{"estado": "nada"}', False), (500, '{"estado": "ok"}', False), (200, '{"estado": "ok"}', True)],
    ids=["sin_fragmento", "estado_distinto", "ambos_correctos"],
)
def test_ejecutar_caso_exige_estado_y_fragmento(estado, texto, ok_esperado):
    class ClienteMinimo:
        def request(self, metodo, ruta, **opciones):
            return SimpleNamespace(status_code=estado, text=texto)

    caso = {"metodo": "GET", "ruta": "/salud", "estado": 200, "contiene": "ok"}
    assert ejecutar_caso(ClienteMinimo(), caso) == (ok_esperado, estado, texto)


@pytest.mark.parametrize("roto, codigo", [(True, 1), (False, 0)], ids=["caso_roto", "todo_cumplido"])
def test_cliente_externo_main_sale_segun_el_resultado(monkeypatch, tmp_path, capsys, roto, codigo):
    variante = _app_sin_min_length() if roto else app
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(httpx2, "Client", lambda **_: TestClient(variante, raise_server_exceptions=False))
    monkeypatch.setattr(sys, "argv", ["cliente_externo.py", "http://127.0.0.1:1"])
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "cliente_externo.py"), run_name="__main__")
    assert salida.value.code == codigo
    assert ("FALLA" in capsys.readouterr().out) is roto


def test_configurar_falsos_arma_una_app_que_responde(tmp_path):
    logica.reiniciar()
    cliente = TestClient(configurar_falsos(tmp_path))
    assert cliente.get("/salud").status_code == 200
    r = cliente.post("/consultas", json={"pregunta": PREGUNTA})
    assert r.status_code == 200
    assert r.json()["fuentes"]
