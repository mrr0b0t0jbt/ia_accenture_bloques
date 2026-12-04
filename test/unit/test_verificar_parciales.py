"""Bloque 39: verificar_parciales.py comprueba el plan de pruebas parciales (PAR-1 a PAR-5)."""
import subprocess
from pathlib import Path

import pytest

import verificar_parciales as vp

RAIZ = Path(__file__).resolve().parents[2]
ENCABEZADO = "| Componente | Entrada | Salida | Doble | Archivo | Defecto introducido | Detectado |\n|---|---|---|---|---|---|---|\n"
PRUEBAS_BUENAS = "def test_uno():\n    pass\n\n\ndef test_dos():\n    pass\n\n\ndef test_contrato_tres():\n    pass\n"


def _fila(nombre, archivo, detectado="sí", defecto="defecto"):
    return f"| {nombre} | entrada | salida | doble | {archivo} | {defecto} | {detectado} |\n"


@pytest.fixture
def espacio(tmp_path, monkeypatch):
    (tmp_path / "docs").mkdir()
    (tmp_path / "t").mkdir()
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _plan(espacio, filas):
    (espacio / "docs" / "pruebas_parciales.md").write_text("# Plan\n\n" + ENCABEZADO + "".join(filas), encoding="utf-8")


def _con_archivos(espacio, n=4, contenido=PRUEBAS_BUENAS, detectado="sí"):
    filas = []
    for i in range(n):
        (espacio / "t" / f"test_{i}.py").write_text(contenido, encoding="utf-8")
        filas.append(_fila(f"c{i}", f"t/test_{i}.py", detectado))
    _plan(espacio, filas)


def test_par1_acepta_un_plan_completo(espacio):
    _con_archivos(espacio)
    assert vp.plan_completo() == (True, "4 componentes con sus archivos")


def test_par1_falla_sin_plan(espacio):
    ok, evidencia = vp.plan_completo()
    assert not ok and "no existe" in evidencia


def test_par1_falla_con_pocos_componentes(espacio):
    _con_archivos(espacio, n=3)
    ok, evidencia = vp.plan_completo()
    assert not ok and "3 componente(s)" in evidencia


def test_par1_falla_si_el_archivo_no_existe_o_hay_celdas_vacias(espacio):
    _con_archivos(espacio)
    (espacio / "t" / "test_0.py").unlink()
    ok, evidencia = vp.plan_completo()
    assert not ok and "no existe t/test_0.py" in evidencia
    _plan(espacio, [_fila(f"c{i}", f"t/test_{i}.py") for i in range(1, 4)] + [_fila("vacio", "")])
    ok, evidencia = vp.plan_completo()
    assert not ok and "vacio" in evidencia


def test_par2_acepta_tres_pruebas_y_una_de_contrato(espacio):
    _con_archivos(espacio)
    assert vp.pruebas_suficientes()[0] is True


def test_par2_falla_con_menos_de_tres_pruebas(espacio):
    _con_archivos(espacio, contenido="def test_uno():\n    pass\n\n\ndef test_contrato_dos():\n    pass\n")
    ok, evidencia = vp.pruebas_suficientes()
    assert not ok and "2 prueba(s)" in evidencia


def test_par2_falla_sin_prueba_de_contrato(espacio):
    _con_archivos(espacio, contenido="def test_a():\n    pass\n\n\ndef test_b():\n    pass\n\n\ndef test_c():\n    pass\n")
    ok, evidencia = vp.pruebas_suficientes()
    assert not ok and "sin test_contrato" in evidencia


@pytest.mark.parametrize(
    "linea",
    [
        "import requests",
        "import httpx",
        "import subprocess",
        "import docker",
        "from fastapi.testclient import TestClient",
        "from servicio.main import app",
        "from servicio import main",
        "valor = os.environ[\"X\"]",
        "valor = os.getenv(\"X\")",
        "from dotenv import load_dotenv",
    ],
)
def test_par3_rechaza_lo_que_toca_el_exterior(espacio, linea):
    _con_archivos(espacio, contenido=PRUEBAS_BUENAS + "\n" + linea + "\n")
    ok, evidencia = vp.pruebas_aisladas()
    assert not ok and "test_0.py" in evidencia


def test_par3_acepta_pruebas_aisladas(espacio):
    _con_archivos(espacio)
    assert vp.pruebas_aisladas()[0] is True


def _resultado(salida, codigo):
    return subprocess.CompletedProcess(args=[], returncode=codigo, stdout=salida, stderr="")


def test_par4_suma_las_pruebas_que_pasan(espacio, monkeypatch):
    _con_archivos(espacio)
    monkeypatch.setattr(vp.subprocess, "run", lambda *a, **k: _resultado("..\n3 passed in 0.1s\n", 0))
    assert vp.pruebas_pasan() == (True, "pasan 12 pruebas")


def test_par4_falla_si_alguna_prueba_falla(espacio, monkeypatch):
    _con_archivos(espacio)
    monkeypatch.setattr(vp.subprocess, "run", lambda *a, **k: _resultado("1 failed, 2 passed in 0.1s\n", 1))
    ok, evidencia = vp.pruebas_pasan()
    assert not ok and "1 failed" in evidencia


@pytest.mark.parametrize("detectado", ["no", "", "tal vez"])
def test_par5_falla_si_un_defecto_no_fue_detectado(espacio, detectado):
    _con_archivos(espacio, detectado=detectado)
    ok, evidencia = vp.defectos_detectados()
    assert not ok and "Detectado" in evidencia


def test_par5_acepta_si_con_y_sin_tilde(espacio):
    _con_archivos(espacio, detectado="si")
    assert vp.defectos_detectados()[0] is True
    _con_archivos(espacio, detectado="sí")
    assert vp.defectos_detectados() == (True, "4 defectos detectados")


def test_par5_falla_si_un_defecto_no_esta_anotado(espacio):
    _plan(espacio, [_fila(f"c{i}", f"t/test_{i}.py", defecto="" if i == 0 else "d") for i in range(4)])
    ok, evidencia = vp.defectos_detectados()
    assert not ok and "sin defecto anotado" in evidencia


def test_ejecutar_devuelve_false_y_lo_dice_si_falta_el_plan(espacio, capsys):
    assert vp.ejecutar() is False
    salida = capsys.readouterr().out
    assert "FALLA PAR-1" in salida
    assert "de 5 comprobaciones cumplidas" in salida


def test_el_plan_real_del_repositorio_cumple_par1_par2_par3_y_par5(monkeypatch):
    monkeypatch.chdir(RAIZ)
    assert len(vp.filas_del_plan()) == 6
    for comprobacion in (vp.plan_completo, vp.pruebas_suficientes, vp.pruebas_aisladas, vp.defectos_detectados):
        ok, evidencia = comprobacion()
        assert ok, evidencia
