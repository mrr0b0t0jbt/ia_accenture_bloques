"""Arranca el servicio por HTTP real (uvicorn) con un índice y un modelo falsos: sin red ni claves.

Sirve para probar el servicio desde fuera (cliente_externo.py, registrar_pruebas.py) sin gastar cuota ni exponer claves.
Escucha solo en 127.0.0.1; el índice falso vive en un directorio temporal que se borra al detenerlo (Ctrl+C).

    python lanzar_servicio_falso.py [puerto]     # 8000 por omisión
"""
import sys
import tempfile
from pathlib import Path

from servicio import logica
from servicio.main import app
from verificar_servicio import ModeloFalso, crear_indice_falso


def configurar_falsos(directorio):
    """Inyecta el índice y el modelo falsos en servicio.logica y devuelve la app lista para servir."""
    logica.configurar(crear_indice_falso(Path(directorio) / "indice"), ModeloFalso(), k=2)
    return app


if __name__ == "__main__":
    import uvicorn

    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    with tempfile.TemporaryDirectory() as directorio:
        uvicorn.run(configurar_falsos(directorio), host="127.0.0.1", port=puerto)
