import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from servicio import errores, logica

RAIZ = Path(__file__).resolve().parents[2]


def _cargar_verificador():
    spec = importlib.util.spec_from_file_location("verificar_servicio_bajo_prueba", RAIZ / "verificar_servicio.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(autouse=True)
def sin_dependencias_entre_pruebas():
    logica.reiniciar()
    yield
    logica.reiniciar()


def test_el_verificador_cumple_las_cinco_comprobaciones(capsys):
    modulo = _cargar_verificador()
    assert modulo.main() == 0
    salida = capsys.readouterr().out
    assert "5 de 5 comprobaciones cumplidas" in salida
    assert "PASA  CA-07" in salida
    assert "FALLA" not in salida


from recuperacion import PreguntaInvalida  # noqa: E402


def test_ca_07_falla_si_el_servicio_acepta_la_pregunta_vacia(monkeypatch, capsys):
    class ConsultaSinLimites(BaseModel):
        pregunta: str

    variante = FastAPI()
    errores.registrar(variante)
    variante.exception_handlers.pop(PreguntaInvalida)  # sin este manejador la pregunta invalida vuelve a dar 500

    @variante.post("/consultas")
    def consultar(consulta: ConsultaSinLimites):
        texto, fuentes = logica.responder(consulta.pregunta)
        return {"respuesta": texto, "fuentes": fuentes}

    modulo = _cargar_verificador()
    monkeypatch.setattr(modulo, "cliente", TestClient(variante))
    assert modulo.main() == 1
    salida = capsys.readouterr().out
    assert "FALLA CA-07" in salida
    assert "PASA  CA-01" in salida


def test_el_verificador_falla_si_responder_devuelve_un_solo_valor(monkeypatch, capsys):
    modulo = _cargar_verificador()
    monkeypatch.setattr(logica, "responder", lambda pregunta: "solo texto")
    assert modulo.main() == 1
    salida = capsys.readouterr().out
    assert "FALLA CA-01" in salida
    assert "PASA  DOC-1" in salida


def test_una_comprobacion_que_lanza_una_excepcion_cuenta_como_fallida(capsys):
    modulo = _cargar_verificador()

    def _explota():
        raise ZeroDivisionError("detalle interno")

    assert modulo.ejecutar([("X-1", "prueba", _explota)]) is False
    salida = capsys.readouterr().out
    assert "FALLA X-1" in salida
    assert "ZeroDivisionError" in salida
    assert "detalle interno" not in salida


@pytest.mark.parametrize(
    "primera, siguiente, ok_esperado",
    [
        ((200, {"respuesta": "r", "fuentes": []}), (200, {}), False),
        ((422, {"codigo": "otro"}), (200, {}), False),
        ((422, {"codigo": "entrada_invalida"}), (500, {}), False),
        ((422, {"codigo": "entrada_invalida"}), (200, {}), True),
    ],
    ids=["acepta_vacia", "codigo_incorrecto", "siguiente_500", "todo_correcto"],
)
def test_ca_07_aislada(monkeypatch, primera, siguiente, ok_esperado):
    class ClientePost:
        def __init__(self):
            self.respuestas = [primera, siguiente]

        def post(self, ruta, json):
            estado, cuerpo = self.respuestas.pop(0)
            return SimpleNamespace(status_code=estado, json=lambda: cuerpo)

    modulo = _cargar_verificador()
    monkeypatch.setattr(modulo, "cliente", ClientePost())
    ok, texto = modulo.ca_07()
    assert ok is ok_esperado
    assert isinstance(texto, str)


def test_el_verificador_deja_las_dependencias_sin_construir():
    modulo = _cargar_verificador()
    assert modulo.main() == 0
    assert logica._dependencias is None
