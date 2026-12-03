"""Verifica la composicion: la levanta, la prueba por HTTP y la apaga siempre (Bloque 38).

    python verificar_stack.py [--con-modelo]       # DOCKER_BIN elige el binario (docker por omision)

Sin --con-modelo corre sin claves ni indice, como verificar_imagen.py: la tabla de casos omite los que necesitan modelo
(CASOS_CON_MODELO) y la interfaz se prueba con una pregunta invalida, cuyo 422 la API devuelve sin llamar al modelo.
Con --con-modelo (claves reales y el indice: COMPOSE_FILE=compose.yaml:compose.indice.yaml) la interfaz debe devolver una
respuesta con fuentes y la tabla de casos se ejecuta completa; esa corrida llama al modelo y cuesta.
Con Podman, apunta DOCKER_HOST al socket de podman system service. Con puertos ocupados, STK-2 falla y lo dice.
Sale con 0 si cumple las siete comprobaciones y con 1 si falla alguna.
"""
import json
import os
import subprocess
import sys

import httpx2

from casos import CASOS, ejecutar_caso
from verificar_imagen import CASOS_CON_MODELO
from verificar_servicio import PREGUNTA

BINARIO = os.environ.get("DOCKER_BIN", "docker")
API = "http://127.0.0.1:8000"
INTERFAZ = "http://127.0.0.1:8081"
SERVICIOS = ("api", "interfaz")
ESPERA_SALUD = 120  # segundos
ESPERA_MODELO = 90  # una consulta real espera al modelo


def compose(*args):
    try:
        r = subprocess.run([BINARIO, "compose", *args], capture_output=True, text=True)
    except FileNotFoundError:
        return 127, f"no se encontro el binario {BINARIO}"
    return r.returncode, (r.stdout + r.stderr).strip()


def ultima_linea(texto):
    lineas = [ln for ln in texto.splitlines() if ln.strip()]
    return lineas[-1][:150] if lineas else "sin mensaje"


def configuracion_valida():
    codigo, texto = compose("config", "--quiet")
    if codigo != 0:
        return False, ultima_linea(texto)
    return True, "compose.yaml es valido"


def arranca():
    codigo, texto = compose("up", "-d", "--build", "--wait", "--wait-timeout", str(ESPERA_SALUD))
    if codigo != 0:
        return False, ultima_linea(texto)
    return True, "compose up --wait termino sin errores"


def _filas(texto):
    texto = texto.strip()
    if not texto:
        return []
    if texto.startswith("["):
        return json.loads(texto)
    return [json.loads(ln) for ln in texto.splitlines() if ln.strip()]


def servicios_sanos():
    codigo, texto = compose("ps", "--format", "json")
    if codigo != 0:
        return False, ultima_linea(texto)
    estados = {f["Service"]: f.get("Health") or f.get("State") for f in _filas(texto)}
    ok = all(estados.get(s) == "healthy" for s in SERVICIOS)
    return ok, f"servicios: {estados}"


def api_responde():
    r = httpx2.get(API + "/salud", timeout=5)
    cuerpo = r.json() if r.status_code == 200 else {}
    ok = r.status_code == 200 and {"estado", "entorno", "modelo", "embeddings"} <= set(cuerpo)
    resumen = {k: cuerpo.get(k) for k in ("estado", "entorno", "modelo", "embeddings")}
    return ok, f"GET {API}/salud -> {r.status_code} {resumen}"


def interfaz_llega_a_api(con_modelo=False):
    if con_modelo:
        r = httpx2.post(INTERFAZ + "/preguntar", json={"pregunta": PREGUNTA}, timeout=ESPERA_MODELO)
        ok = r.status_code == 200 and "fuentes" in r.json()
        return ok, f"pregunta valida -> {r.status_code}: {r.text[:60]}"
    r = httpx2.post(INTERFAZ + "/preguntar", json={"pregunta": "a"}, timeout=10)
    ok = r.status_code == 422 and "entrada_invalida" in r.text
    return ok, f"pregunta invalida -> {r.status_code}: {r.text[:60]}"


def casos_pasan(con_modelo=False):
    casos = CASOS if con_modelo else [c for c in CASOS if c["id"] not in CASOS_CON_MODELO]
    with httpx2.Client(base_url=API, timeout=ESPERA_MODELO if con_modelo else 10) as cliente:
        resultados = [ejecutar_caso(cliente, c) for c in casos]
    bien = sum(1 for ok, _, _ in resultados if ok)
    omitidos = "" if con_modelo else f" ({' y '.join(CASOS_CON_MODELO)} omitidos: necesitan modelo)"
    return bien == len(casos), f"{bien} de {len(casos)} casos en la API{omitidos}"


def baja_limpia():
    compose("down")
    _, restantes = compose("ps", "-q")
    return restantes == "", "no queda ningun contenedor del proyecto"


def comprobaciones(con_modelo=False):
    return [
        ("STK-1", "compose.yaml valido", configuracion_valida),
        ("STK-2", "los servicios arrancan", arranca),
        ("STK-3", "todos los servicios sanos", servicios_sanos),
        ("STK-4", "la API responde", api_responde),
        ("STK-5", "la interfaz llega a la API", lambda: interfaz_llega_a_api(con_modelo)),
        ("STK-6", "la tabla de casos pasa", lambda: casos_pasan(con_modelo)),
        ("STK-7", "se apaga sin dejar restos", baja_limpia),
    ]


def ejecutar(con_modelo=False):
    cumplidas = 0
    lista = comprobaciones(con_modelo)
    try:
        for i, (id_, descripcion, prueba) in enumerate(lista):
            try:
                ok, evidencia = prueba()
            except Exception as error:
                ok, evidencia = False, f"error: {error!r}"
            estado = "PASA " if ok else "FALLA"
            print(f"{estado} {id_} {descripcion} -> {evidencia}")
            cumplidas += 1 if ok else 0
            if i <= 1 and not ok:
                print("Se detiene: sin servicios arrancados el resto no tiene sentido.")
                break
    finally:
        compose("down")
    print(f"\n{cumplidas} de {len(lista)} comprobaciones cumplidas")
    return cumplidas == len(lista)


def main(argv):
    if any(a != "--con-modelo" for a in argv):
        print("uso: python verificar_stack.py [--con-modelo]")
        return 2
    return 0 if ejecutar(con_modelo="--con-modelo" in argv) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
