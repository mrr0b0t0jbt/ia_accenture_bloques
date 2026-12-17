"""Sigue el README al pie de la letra sobre un clon limpio.

Uso:
    python probar_en_frio.py
Se ejecuta desde la raiz del repositorio, con todo guardado en git: solo lo
que esta en un commit llega al clon. No usa claves ni gasta nada: el servicio
se arranca con las claves vacias y la consulta es una pregunta invalida.

Pasos: FRIO-1 clon, FRIO-2 instalacion (comandos del README), FRIO-3 pruebas
(el comando de la seccion de pruebas del README), FRIO-4 arranque sin Docker
(la linea con uvicorn de la seccion de arranque) y FRIO-5 una pregunta
invalida a POST /consultas, que debe volver con el error uniforme (422).

Desvios respecto de la clase, medidos contra este repositorio:
- Las funciones reciben la raiz del proyecto para poder probarse.
- Los comandos de instalacion omiten los de preparacion del README (git clone,
  cd, source, activacion de Windows, lineas con marcadores como <url>).
- lineas_de_codigo no pierde la primera orden de un bloque sin lenguaje.
- El comando de pruebas sale de la seccion de pruebas del README del clon.
- FRIO-5 no pide una respuesta real: este servicio, sin claves ni indice, no
  puede responder; se comprueba el error uniforme de una entrada invalida.
- Cada comando tiene un tope de tiempo.
"""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path

from verificar_readme import README, VALLA, cuerpo_de

WINDOWS = os.name == "nt"
PUERTO = 8000
TOPE_DE_UN_COMANDO = 1500
INTENTOS_DE_SALUD = 120
PREGUNTA_INVALIDA = "x"
PREPARACION = ("git clone", "cd ", "source ", ".venv\\")


def lineas_de_codigo(texto, clave, contiene=None):
    """Lineas del primer bloque de la seccion clave (el que tenga contiene, si se pide)."""
    cuerpo = cuerpo_de(texto, clave)
    for bloque in re.findall(VALLA + r"[^\n]*\n(.*?)" + VALLA, cuerpo, re.S):
        lineas = [ln.strip() for ln in bloque.splitlines()]
        lineas = [ln for ln in lineas if ln and not ln.startswith("#")]
        if contiene is None or any(contiene in ln for ln in lineas):
            return lineas
    return []


def ordenes_de_instalacion(texto):
    """Comandos de la seccion de instalacion sin los de preparacion ni los marcadores."""
    return [
        ln for ln in lineas_de_codigo(texto, "instalacion")
        if not ln.startswith(PREPARACION) and "<" not in ln
    ]


def orden_de_pruebas(texto):
    """Primera orden con pytest del primer bloque de la seccion de pruebas que la tenga."""
    lineas = lineas_de_codigo(texto, "pruebas", "pytest")
    return next((ln for ln in lineas if "pytest" in ln), None)


def ejecutar(orden, carpeta, entorno, tope=TOPE_DE_UN_COMANDO):
    try:
        r = subprocess.run(
            orden, shell=True, cwd=carpeta, env=entorno,
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=tope,
        )
    except subprocess.TimeoutExpired:
        return 124, f"tardo mas de {tope} s"
    texto = r.stdout + r.stderr
    salida = [ln for ln in texto.splitlines() if ln.strip()]
    return r.returncode, (salida[-1][:110] if salida else "")


def carpeta_scripts(venv):
    """Donde el entorno virtual deja pip y uvicorn."""
    return venv / ("Scripts" if WINDOWS else "bin")


def detener(proceso):
    """Cierra el servicio y todo lo que arranco para dejarlo en marcha."""
    if WINDOWS:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proceso.pid)],
            capture_output=True,
        )
    else:
        proceso.terminate()
    proceso.wait()


def lanzar(orden, carpeta, entorno):
    """Arranca el servicio en segundo plano y devuelve el proceso."""
    return subprocess.Popen(
        orden, shell=True, cwd=carpeta, env=entorno,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def puerto_libre():
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", PUERTO)) != 0


def pedir(ruta, cuerpo=None):
    """Devuelve (estado, json); un 4xx o 5xx no lanza."""
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}{ruta}", data=datos,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=5) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def esperar_salud():
    for _ in range(INTENTOS_DE_SALUD):
        try:
            return pedir("/salud")[1]
        except OSError:
            time.sleep(0.5)
    return None


def paso(resultados, id_, nombre, ok, evidencia):
    resultados.append((id_, nombre, ok, evidencia))
    marca = "PASA " if ok else "FALLA"
    linea = f"{marca} {id_} {nombre} -> {evidencia}"
    print(textwrap.fill(linea, 70, subsequent_indent="      "))
    return ok


def avisar_si_hay_cambios_sin_guardar(raiz):
    r = subprocess.run(
        ["git", "status", "--porcelain"], cwd=raiz, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    sucios = [ln for ln in r.stdout.splitlines() if ln.strip()]
    if sucios:
        print(f"AVISO: {len(sucios)} cambios sin guardar en git; el clon no los recibe")


def recorrido(resultados, raiz=Path(".")):
    raiz = Path(raiz)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        clon = Path(tmp) / "proyecto"
        r = subprocess.run(
            ["git", "clone", "--quiet", str(raiz), str(clon)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        archivos = []
        if r.returncode == 0:
            archivos = subprocess.run(
                ["git", "ls-files"], cwd=clon, capture_output=True,
                text=True, encoding="utf-8", errors="replace",
            ).stdout.split()
        if not paso(resultados, "FRIO-1", "clon limpio",
                    r.returncode == 0 and bool(archivos),
                    f"{len(archivos)} archivos llegan desde git"):
            return
        avisar_si_hay_cambios_sin_guardar(raiz)
        texto = (clon / README).read_text(encoding="utf-8")
        entorno = dict(os.environ)
        scripts = carpeta_scripts(clon / ".venv")
        entorno["PATH"] = f"{scripts}{os.pathsep}" + entorno["PATH"]
        entorno.pop("PYTHONPATH", None)
        entorno.pop("VIRTUAL_ENV", None)
        entorno["PYTHONUTF8"] = "1"
        entorno["CLAUDE_API_KEY"] = ""
        entorno["GEMINI_API_KEY"] = ""
        pasos = ordenes_de_instalacion(texto)
        if not pasos:
            paso(resultados, "FRIO-2", "instalacion", False,
                 "el README no trae comandos de instalacion")
            return
        for orden in pasos:
            codigo, ultima = ejecutar(orden, clon, entorno)
            if codigo != 0:
                paso(resultados, "FRIO-2", "instalacion", False,
                     f"{orden!r} termina con {codigo}: {ultima}")
                return
        paso(resultados, "FRIO-2", "instalacion", True,
             f"{len(pasos)} comandos del README terminaron bien")
        prueba = orden_de_pruebas(texto)
        if prueba is None:
            paso(resultados, "FRIO-3", "pruebas", False,
                 "el README no trae el comando de pruebas")
        else:
            codigo, ultima = ejecutar(prueba, clon, entorno)
            paso(resultados, "FRIO-3", "pruebas", codigo == 0, ultima)
        arranque = lineas_de_codigo(texto, "arrancar", "uvicorn")
        if not arranque:
            paso(resultados, "FRIO-4", "arranque", False,
                 "el README no dice como arrancar sin Docker")
            return
        if not puerto_libre():
            paso(resultados, "FRIO-4", "arranque", False,
                 f"el puerto {PUERTO} esta ocupado; detiene lo que lo usa")
            return
        orden = arranque[0] if WINDOWS else "exec " + arranque[0]
        servidor = lanzar(orden, clon, entorno)
        try:
            salud = esperar_salud()
            paso(resultados, "FRIO-4", "arranque", salud is not None,
                 f"/salud responde {salud}" if salud else
                 f"el servicio no respondio en {INTENTOS_DE_SALUD // 2} segundos")
            if salud:
                estado, cuerpo = pedir("/consultas", {"pregunta": PREGUNTA_INVALIDA})
                codigo = cuerpo.get("codigo")
                ok = estado == 422 and codigo == "entrada_invalida"
                paso(resultados, "FRIO-5", "entrada invalida", ok,
                     f"POST /consultas con una pregunta invalida: {estado} {codigo}")
        finally:
            detener(servidor)


def main(raiz=Path(".")):
    resultados = []
    recorrido(resultados, raiz)
    cumplidas = sum(ok for _, _, ok, _ in resultados)
    print(f"\n{cumplidas} de {len(resultados)} pasos cumplidos")
    return 0 if resultados and all(ok for _, _, ok, _ in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
