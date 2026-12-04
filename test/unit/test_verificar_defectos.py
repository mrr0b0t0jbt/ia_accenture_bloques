"""Bloque 39: verificar_defectos.py introduce un defecto en una copia y dice si una prueba lo ve."""
import subprocess
import sys
from pathlib import Path

import pytest

import verificar_defectos

RAIZ = Path(__file__).resolve().parents[2]
CANARIO = "CANARIO-B39-env-1b9c"

MODULO = "def doble(n):\n    return n * 2\n"
PRUEBA = "from modulo import doble\n\n\ndef test_doble():\n    assert doble(2) == 4\n\n\ndef test_doble_de_cero():\n    assert doble(0) == 0\n"
PRUEBA_DEBIL = "from modulo import doble\n\n\ndef test_doble_de_cero():\n    assert doble(0) == 0\n"
PRUEBA_DE_LA_COPIA = (
    "from pathlib import Path\n\n\n"
    "def test_la_copia_trae_los_demas_archivos():\n    assert Path(\"otro.txt\").exists()\n\n\n"
    "def test_la_copia_no_trae_el_env():\n    assert not Path(\".env\").exists()\n\n\n"
    "def test_la_copia_no_trae_el_indice():\n    assert not Path(\"vectorstore\").exists()\n"
)


@pytest.fixture
def proyecto(tmp_path, monkeypatch):
    (tmp_path / "modulo.py").write_text(MODULO, encoding="utf-8")
    (tmp_path / "test_modulo.py").write_text(PRUEBA, encoding="utf-8")
    (tmp_path / "test_debil.py").write_text(PRUEBA_DEBIL, encoding="utf-8")
    (tmp_path / "test_copia.py").write_text(PRUEBA_DE_LA_COPIA, encoding="utf-8")
    (tmp_path / "otro.txt").write_text("otro", encoding="utf-8")
    (tmp_path / ".env").write_text(f"CLAVE={CANARIO}\n", encoding="utf-8")
    (tmp_path / "vectorstore").mkdir()
    (tmp_path / "vectorstore" / "indice.bin").write_bytes(b"0")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_detecta_un_defecto_que_una_prueba_ve(proyecto, capsys):
    assert verificar_defectos.main("modulo.py", "n * 2", "n * 3", "test_modulo.py") == 0
    salida = capsys.readouterr().out
    assert "DETECTADO: fallan 1 prueba(s) de test_modulo.py" in salida
    assert "test_doble" in salida


def test_dice_cuando_ninguna_prueba_ve_el_defecto(proyecto, capsys):
    assert verificar_defectos.main("modulo.py", "n * 2", "n * 3", "test_debil.py") == 1
    assert "NO DETECTADO" in capsys.readouterr().out


@pytest.mark.parametrize("viejo", ["no esta", "n"])
def test_exige_que_el_texto_aparezca_exactamente_una_vez(proyecto, capsys, viejo):
    assert verificar_defectos.main("modulo.py", viejo, "x", "test_modulo.py") == 2
    assert "exactamente una vez" in capsys.readouterr().out


def test_un_archivo_o_prueba_inexistente_devuelve_2(proyecto, capsys):
    assert verificar_defectos.main("falta.py", "a", "b", "test_modulo.py") == 2
    assert verificar_defectos.main("modulo.py", "n * 2", "n * 3", "falta.py") == 2
    assert "no existe" in capsys.readouterr().out


def test_no_modifica_el_original(proyecto):
    verificar_defectos.main("modulo.py", "n * 2", "n * 3", "test_modulo.py")
    assert (proyecto / "modulo.py").read_text(encoding="utf-8") == MODULO


def test_la_copia_no_trae_el_env_ni_el_indice_pero_si_el_resto(proyecto, capsys):
    assert verificar_defectos.main("modulo.py", "n * 2", "n * 3", "test_copia.py") == 1
    assert "NO DETECTADO" in capsys.readouterr().out


def test_la_lista_de_ignorados_incluye_env_e_indice():
    patrones = verificar_defectos.IGNORAR(".", [".env", "vectorstore", ".git", ".venv", "otro.txt"])
    assert {".env", "vectorstore", ".git", ".venv"} <= set(patrones)
    assert "otro.txt" not in patrones


def test_el_script_sin_argumentos_muestra_el_uso_y_sale_con_2():
    r = subprocess.run([sys.executable, str(RAIZ / "verificar_defectos.py")], capture_output=True, text=True, cwd=RAIZ)
    assert r.returncode == 2
    assert "Uso:" in r.stdout
