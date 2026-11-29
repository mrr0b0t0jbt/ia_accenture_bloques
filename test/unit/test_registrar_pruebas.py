"""Registro Markdown de la tabla de casos (registrar_pruebas.py), escrito en tmp_path y sin red."""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from casos import CASOS
from registrar_pruebas import describir, registrar, verificar_cobertura
from servicio import logica
from servicio.main import app
from verificar_servicio import ModeloFalso, crear_indice_falso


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
