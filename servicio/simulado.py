"""Modo simulado del servicio (Bloque 40): arranca la API con el indice y el modelo de servicio/simulacion.py.

Se activa con `uvicorn servicio.simulado:app` (compose.simulado.yaml). Importarlo inyecta los falsos en servicio.logica,
por eso las pruebas importan servicio.simulacion y no este modulo.
"""
from servicio import logica
from servicio.main import app  # noqa: F401  (se reexporta para uvicorn)
from servicio.simulacion import IndiceSimulado, ModeloSimulado

logica.configurar(IndiceSimulado(), ModeloSimulado(), k=3)
