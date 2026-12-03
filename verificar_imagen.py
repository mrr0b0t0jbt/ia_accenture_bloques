"""Verifica una imagen ya construida: la levanta, la prueba por HTTP y la borra.

    python verificar_imagen.py [imagen]        # asistente-vulnerabilidades:0.2 por omision
    DOCKER_BIN=podman python verificar_imagen.py [imagen]

Con podman, construye la imagen con `--format docker`: con el formato OCI por omision se descarta el HEALTHCHECK.
La tabla de casos se ejecuta sin los que necesitan modelo, claves e indice (CASOS_CON_MODELO): se miden con las claves reales.
Sale con 0 si cumple todas las comprobaciones y con 1 si falla alguna.
"""
import os
import subprocess
import sys
import time

import httpx2

from casos import CASOS, ejecutar_caso

BINARIO = os.environ.get("DOCKER_BIN", "docker")
IMAGEN_POR_OMISION = "asistente-vulnerabilidades:0.2"
NOMBRE = "verificacion-imagen"
PUERTO = 8099
BASE = f"http://127.0.0.1:{PUERTO}"
CASOS_CON_MODELO = ("V-01", "V-04")


def docker(*args):
    try:
        r = subprocess.run([BINARIO, *args], capture_output=True, text=True)
    except FileNotFoundError:
        return 127, f"no se encontro el binario {BINARIO}"
    return r.returncode, (r.stdout + r.stderr).strip()


def arrancar(imagen):
    return docker("run", "-d", "--name", NOMBRE, "-p", f"{PUERTO}:8000", imagen)


def esperar(url, segundos=20):
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            if httpx2.get(url, timeout=2).status_code == 200:
                return True
        except httpx2.HTTPError:
            pass
        time.sleep(0.5)
    return False


def existe_imagen(imagen):
    codigo, salida = docker("image", "inspect", imagen)
    if codigo != 0:
        return False, f"no existe la imagen {imagen} ({salida[:80]})"
    return True, f"imagen {imagen}"


def responde_salud():
    return esperar(BASE + "/salud"), f"GET /salud en el puerto {PUERTO}"


def usuario_comun():
    _, uid = docker("exec", NOMBRE, "id", "-u")
    return uid.isdigit() and uid != "0", f"uid del proceso: {uid}"


def sin_claves():
    codigo, hallados = docker(
        "exec", NOMBRE, "find", "/app", "(", "-name", ".env*", "-o", "-name", ".git", "-o", "-name", ".venv", ")"
    )
    return codigo == 0 and hallados == "", f"claves o git dentro de /app: {hallados.split() or 'ninguno'}"


def casos_pasan():
    casos = [c for c in CASOS if c["id"] not in CASOS_CON_MODELO]
    bien = 0
    with httpx2.Client(base_url=BASE, timeout=10) as cliente:
        for caso in casos:
            try:
                ok, _, _ = ejecutar_caso(cliente, caso)
            except httpx2.TransportError:
                ok = False
            bien += ok
    omitidos = ", ".join(CASOS_CON_MODELO)
    return bien == len(casos), f"{bien} de {len(casos)} casos (omitidos por necesitar modelo y claves: {omitidos})"


def con_salud():
    plantilla = "{{if .State.Health}}{{.State.Health.Status}}{{else}}sin healthcheck{{end}}"
    estado = ""
    for _ in range(20):
        _, estado = docker("inspect", "-f", plantilla, NOMBRE)
        if estado in ("healthy", "unhealthy", "sin healthcheck"):
            break
        time.sleep(1)
    pista = " (con podman construye con --format docker)" if estado == "sin healthcheck" else ""
    return estado == "healthy", f"estado de salud: {estado}{pista}"


def comprobaciones(imagen):
    return [
        ("IMG-1", "la imagen existe", lambda: existe_imagen(imagen)),
        ("IMG-2", "el contenedor responde en /salud", responde_salud),
        ("IMG-3", "no corre como administrador", usuario_comun),
        ("IMG-4", "sin claves ni git dentro", sin_claves),
        ("IMG-5", "la tabla de casos pasa", casos_pasan),
        ("IMG-6", "el contenedor se declara sano", con_salud),
    ]


def ejecutar(imagen):
    lista = comprobaciones(imagen)
    cumplidas = 0
    try:
        docker("rm", "-f", NOMBRE)
        for i, (id_, descripcion, prueba) in enumerate(lista):
            if i == 1:
                codigo, salida = arrancar(imagen)
                if codigo != 0:
                    print(f"FALLA {id_} no se pudo arrancar el contenedor -> {salida[:200]}")
                    break
            try:
                ok, evidencia = prueba()
            except Exception as error:
                ok, evidencia = False, f"error: {error!r}"
            estado = "PASA " if ok else "FALLA"
            print(f"{estado} {id_} {descripcion} -> {evidencia}")
            cumplidas += 1 if ok else 0
            if i == 0 and not ok:
                break
    finally:
        docker("rm", "-f", NOMBRE)
    print(f"\n{cumplidas} de {len(lista)} comprobaciones cumplidas")
    return cumplidas == len(lista)


if __name__ == "__main__":
    imagen = sys.argv[1] if len(sys.argv) > 1 else IMAGEN_POR_OMISION
    sys.exit(0 if ejecutar(imagen) else 1)
