"""Servicio web del asistente. Deja src/ en sys.path para que todos los módulos del paquete importen la lógica del curso."""
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
