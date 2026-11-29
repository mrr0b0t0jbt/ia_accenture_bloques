import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
SCRIPT = RAIZ / "crear_ficha.py"


def _crear(cwd):
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=cwd, capture_output=True, text=True, timeout=60)


def test_crea_la_ficha_con_las_cinco_secciones(tmp_path):
    r = _crear(tmp_path)
    assert (r.returncode, r.stdout.strip()) == (0, "Ficha creada en docs/ficha_diseno_funcional.md")
    texto = (tmp_path / "docs" / "ficha_diseno_funcional.md").read_text(encoding="utf-8")
    for titulo in ("## 1. Problema de negocio", "## 2. Requerimientos y alcance (MVP)",
                   "## 3. Arquitectura de la solución", "## 4. Criterios de aceptación",
                   "## 5. Plan de construcción por hitos"):
        assert titulo in texto
    assert texto.count("[COMPLETAR") == 7
    assert texto.count("[PENDIENTE") == 2


def test_no_sobrescribe_una_ficha_existente(tmp_path):
    (tmp_path / "docs").mkdir()
    ficha = tmp_path / "docs" / "ficha_diseno_funcional.md"
    ficha.write_text("mi trabajo", encoding="utf-8")
    r = _crear(tmp_path)
    assert r.returncode != 0
    assert "ya existe: no se sobrescribe" in r.stderr
    assert ficha.read_text(encoding="utf-8") == "mi trabajo"

