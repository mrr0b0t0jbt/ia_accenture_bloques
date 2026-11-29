"""Ejecuta la tabla de casos (casos.py) contra el servicio y deja el resultado en un registro Markdown.

Cómo correrlo, con el servicio ya levantado:

    python registrar_pruebas.py http://127.0.0.1:8000 --modo "indice y modelo falsos"

Escribe docs/registro_pruebas.md. Sale con 0 si todos los casos se cumplen y con 1 si alguno falla,
si la tabla no cubre lo mínimo o si no hay servicio.
"""
import json
import sys
from datetime import date
from pathlib import Path

import httpx2

from casos import CASOS, ejecutar_caso

RUTA = "docs/registro_pruebas.md"


def verificar_cobertura(casos):
    """Devuelve los problemas de cobertura de la tabla; vacía si cumple el mínimo."""
    validos = [c for c in casos if c["id"].startswith("V-")]
    invalidos = [c for c in casos if c["id"].startswith("I-")]
    problemas = []
    if len(validos) < 3:
        problemas.append(f"hay {len(validos)} casos validos y se piden 3")
    if len(invalidos) < 5:
        problemas.append(f"hay {len(invalidos)} casos invalidos y se piden 5")
    for estado in (404, 405, 422):
        if not any(c["estado"] == estado for c in invalidos):
            problemas.append(f"ningun caso invalido espera el estado {estado}")
    return problemas


def describir(caso):
    """Resume la petición en una línea apta para una celda de tabla Markdown."""
    if "contenido" in caso:
        cuerpo = caso["contenido"]
    elif "json" in caso:
        cuerpo = json.dumps(caso["json"], ensure_ascii=False)
    else:
        cuerpo = ""
    if len(cuerpo) > 40:
        cuerpo = cuerpo[:40] + "..."
    texto = f"{caso['metodo']} {caso['ruta']}" + (f" {cuerpo}" if cuerpo else "")
    return texto.replace("|", "/")


def registrar(base_url, ruta=RUTA, cliente=None, etiqueta=None):
    """Ejecuta los casos, escribe el registro en ruta y devuelve (cumplidos, total)."""
    if cliente is None:
        cliente = httpx2.Client(base_url=base_url, timeout=10)
    filas = []
    cumplidos = 0
    for caso in CASOS:
        ok, estado, _ = ejecutar_caso(cliente, caso)
        cumplidos += ok
        filas.append(
            f"| {caso['id']} | {caso['descripcion']} | {describir(caso)} | {caso['estado']} | {estado} | {'PASA' if ok else 'FALLA'} |"
        )
    lineas = [
        "# Registro de pruebas de la API",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Servicio probado: {base_url} (cliente: httpx2)",
        *([f"Modo: {etiqueta}"] if etiqueta else []),
        f"Resultado: {cumplidos} de {len(CASOS)} casos cumplidos",
        "",
        "| Caso | Descripcion | Peticion | Esperado | Obtenido | Resultado |",
        "|---|---|---|---|---|---|",
        *filas,
    ]
    destino = Path(ruta)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return cumplidos, len(CASOS)


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    opciones = sys.argv[2:]
    etiqueta = " ".join(opciones[opciones.index("--modo") + 1:]) if "--modo" in opciones else None
    problemas = verificar_cobertura(CASOS)
    for problema in problemas:
        print(f"ERROR: {problema}")
    if problemas:
        sys.exit(1)
    try:
        cumplidos, total = registrar(base, etiqueta=etiqueta or None)
    except httpx2.ConnectError:
        sys.exit(f"No se pudo conectar a {base}. Arranca el servicio.")
    print(f"Registro escrito en {RUTA}: {cumplidos} de {total} casos")
    sys.exit(0 if cumplidos == total else 1)
