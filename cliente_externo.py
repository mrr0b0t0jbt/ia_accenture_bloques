"""Cliente externo: ejecuta la tabla de casos (casos.py) contra el servicio corriendo de verdad, por HTTP con httpx2.

Cómo correrlo, con el servicio ya levantado (p. ej. python lanzar_servicio_falso.py):

    python cliente_externo.py [http://127.0.0.1:8000]

Sale con 0 si todos los casos se cumplen y con 1 si alguno falla o no hay servicio.
"""
import sys

import httpx2

from casos import CASOS, ejecutar_caso


def main(base_url, cliente=None):
    if cliente is None:
        cliente = httpx2.Client(base_url=base_url, timeout=10)
    salud = cliente.get("/salud")
    if salud.status_code != 200:
        print(f"/salud responde {salud.status_code}: el servicio no esta listo")
        return False
    cumplidos = 0
    for caso in CASOS:
        try:
            ok, estado, _ = ejecutar_caso(cliente, caso)
        except httpx2.TransportError as error:
            ok, estado = False, f"error de transporte ({type(error).__name__})"
        resultado = "PASA " if ok else "FALLA"
        print(f"{resultado} {caso['id']} {caso['metodo']} {caso['ruta']} -> esperado {caso['estado']}, obtenido {estado}")
        cumplidos += ok
    print(f"\n{cumplidos} de {len(CASOS)} casos cumplidos")
    return cumplidos == len(CASOS)


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    try:
        todo_cumple = main(base)
    except httpx2.ConnectError:
        sys.exit(f"No se pudo conectar a {base}. Arranca el servicio.")
    sys.exit(0 if todo_cumple else 1)
