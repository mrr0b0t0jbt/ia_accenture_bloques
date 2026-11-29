"""Registro Markdown de la tabla de casos (registrar_pruebas.py), escrito en tmp_path y sin red."""
import runpy
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import httpx2
import pytest
from fastapi.testclient import TestClient

from casos import CASOS, ejecutar_caso
from registrar_pruebas import describir, registrar, verificar_cobertura
from servicio import logica
from servicio.main import app
from verificar_servicio import ModeloFalso, crear_indice_falso

RAIZ = Path(__file__).resolve().parents[2]
VALIDOS = [{"id": f"V-0{i}", "estado": 200} for i in (1, 2, 3)]
INVALIDOS = [{"id": f"I-0{i}", "estado": e} for i, e in enumerate((404, 405, 422, 422, 422), start=1)]


class _ClienteConUnFallo:
    """Delega en TestClient(app), salvo /salud (V-02), que responde 500."""

    def __init__(self, **opciones):
        self._real = TestClient(app)

    def request(self, metodo, ruta, **opciones):
        r = self._real.request(metodo, ruta, **opciones)
        return SimpleNamespace(status_code=500, text=r.text) if ruta == "/salud" else r


@pytest.fixture(autouse=True)
def indice_y_modelo_falsos(tmp_path):
    logica.configurar(crear_indice_falso(tmp_path / "indice"), ModeloFalso(), k=2)
    yield
    logica.reiniciar()


def test_cobertura_incompleta_da_los_tres_mensajes():
    casos = [
        {"id": "V-01", "estado": 200},
        {"id": "I-01", "estado": 422},
        {"id": "I-02", "estado": 422},
    ]
    assert verificar_cobertura(casos) == [
        "hay 1 casos validos y se piden 3",
        "hay 2 casos invalidos y se piden 5",
        "ningun caso invalido espera el estado 404",
        "ningun caso invalido espera el estado 405",
    ]


def test_describir_resume_la_peticion():
    assert describir({"metodo": "GET", "ruta": "/salud"}) == "GET /salud"
    assert describir({"metodo": "POST", "ruta": "/consultas", "json": {}}) == "POST /consultas {}"
    assert describir({"metodo": "POST", "ruta": "/consultas", "contenido": '{"pregunta": '}) == 'POST /consultas {"pregunta": '


def test_describir_recorta_a_40_caracteres_y_escapa_la_barra():
    descripcion = describir({"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "a|b" + "x" * 60}})
    assert descripcion == 'POST /consultas {"pregunta": "a/b' + "x" * 23 + "..."
    assert "|" not in descripcion


def test_registrar_escribe_el_markdown(tmp_path):
    ruta = tmp_path / "docs" / "registro_pruebas.md"
    cumplidos, total = registrar("http://testserver", ruta=ruta, cliente=TestClient(app), etiqueta="pruebas internas")
    assert (cumplidos, total) == (len(CASOS), len(CASOS))
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    assert lineas[0] == "# Registro de pruebas de la API"
    assert f"Fecha: {date.today().isoformat()}" in lineas
    assert "Servicio probado: http://testserver (cliente: httpx2)" in lineas
    assert "Modo: pruebas internas" in lineas
    assert f"Resultado: {len(CASOS)} de {len(CASOS)} casos cumplidos" in lineas
    assert "| Caso | Descripcion | Peticion | Esperado | Obtenido | Resultado |" in lineas
    filas = [linea for linea in lineas if linea.startswith("| V-") or linea.startswith("| I-")]
    assert len(filas) == len(CASOS)
    assert filas[0].startswith("| V-01 |")
    assert filas[0].endswith("| 200 | 200 | PASA |")
    assert "\t" not in ruta.read_text(encoding="utf-8")


def test_registrar_sin_etiqueta_no_escribe_modo(tmp_path):
    ruta = tmp_path / "registro.md"
    registrar("http://testserver", ruta=ruta, cliente=TestClient(app))
    assert "Modo:" not in ruta.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "casos, problemas",
    [
        (VALIDOS + INVALIDOS, []),
        (VALIDOS[:2] + INVALIDOS, ["hay 2 casos validos y se piden 3"]),
        (VALIDOS + INVALIDOS[:4], ["hay 4 casos invalidos y se piden 5"]),
    ],
    ids=["3_validos_5_invalidos", "2_validos", "4_invalidos"],
)
def test_cobertura_en_el_limite(casos, problemas):
    assert verificar_cobertura(casos) == problemas


def test_describir_en_el_limite_de_40_caracteres():
    assert describir({"metodo": "POST", "ruta": "/x", "contenido": "a" * 40}) == "POST /x " + "a" * 40
    assert describir({"metodo": "POST", "ruta": "/x", "contenido": "a" * 41}) == "POST /x " + "a" * 40 + "..."


def test_registrar_marca_falla_en_el_caso_que_no_cumple(tmp_path):
    ruta = tmp_path / "registro.md"
    assert registrar("http://testserver", ruta=ruta, cliente=_ClienteConUnFallo()) == (len(CASOS) - 1, len(CASOS))
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    assert f"Resultado: {len(CASOS) - 1} de {len(CASOS)} casos cumplidos" in lineas
    filas = [linea for linea in lineas if linea.startswith("| V-") or linea.startswith("| I-")]
    assert len(filas) == len(CASOS)
    for fila in filas:
        if fila.startswith("| V-02 |"):
            assert fila.endswith("| 200 | 500 | FALLA |")
        else:
            assert fila.endswith("| PASA |")


def _correr_main(monkeypatch, tmp_path, cliente):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(httpx2, "Client", cliente)
    monkeypatch.setattr(sys, "argv", ["registrar_pruebas.py", "http://127.0.0.1:1"])
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "registrar_pruebas.py"), run_name="__main__")
    return salida.value.code


def test_main_frena_si_la_tabla_no_cubre_el_minimo(monkeypatch, tmp_path, capsys):
    incompleta = [c for c in CASOS if c["id"] in {"V-01", "V-02", "V-03", "I-01", "I-07", "I-08"}]
    monkeypatch.setitem(sys.modules, "casos", SimpleNamespace(CASOS=incompleta, ejecutar_caso=ejecutar_caso))
    assert _correr_main(monkeypatch, tmp_path, lambda **_: TestClient(app)) == 1
    assert "ERROR: hay 3 casos invalidos y se piden 5" in capsys.readouterr().out
    assert not (tmp_path / "docs" / "registro_pruebas.md").exists()


def test_main_sale_con_1_si_un_caso_falla(monkeypatch, tmp_path, capsys):
    assert _correr_main(monkeypatch, tmp_path, _ClienteConUnFallo) == 1
    assert f"{len(CASOS) - 1} de {len(CASOS)} casos" in capsys.readouterr().out
    assert "| FALLA |" in (tmp_path / "docs" / "registro_pruebas.md").read_text(encoding="utf-8")


def test_main_sale_con_0_si_todo_cumple(monkeypatch, tmp_path, capsys):
    assert _correr_main(monkeypatch, tmp_path, lambda **_: TestClient(app)) == 0
    assert f"Registro escrito en docs/registro_pruebas.md: {len(CASOS)} de {len(CASOS)} casos" in capsys.readouterr().out
