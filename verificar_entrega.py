"""Verifica la entrega completa de la unidad: composicion, README, verificacion cruzada y secretos.

Uso:
    python verificar_entrega.py            # DOCKER_BIN elige el binario (docker por omision)

Siete comprobaciones ENT-1..ENT-7 sobre el conjunto de lo que se entrega. Termina con codigo 0 solo si
cumple las siete. Nunca imprime la salida de `docker compose config`: con un .env real contiene los valores.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

BINARIO = os.environ.get("DOCKER_BIN", "docker")
IMAGEN_API = "asistente-vulnerabilidades/api:0.3"
SECCIONES = (
    "Requisitos",
    "Configuración",
    "Cómo arrancar",
    "Cómo comprobar que funciona",
    "Cómo detener",
    "Problemas frecuentes",
)
CRITERIOS = [f"VC-{n}" for n in range(1, 7)]
ESTADOS = ("PASA", "FALLA")
DECISIONES = ("aceptado", "rechazado", "aplazado")
RUTA_README = Path("README.md")
RUTA_EJEMPLO = Path(".env.example")
RUTA_REVISION = Path("docs/verificacion_cruzada.md")
EXTENSIONES = "py|md|yaml|yml|txt|ini|png|json|toml|sh"
FRASE_UNICAMENTE = "Se siguió únicamente: README.md"
RESUMEN_LIMPIO = "5 de 5 comprobaciones cumplidas"


def leer(ruta):
    ruta = Path(ruta)
    return ruta.read_text(encoding="utf-8") if ruta.exists() else None


def correr(argumentos):
    """Ejecuta un comando y devuelve (codigo, salida estandar, salida de error). Los tests lo sustituyen."""
    try:
        r = subprocess.run(argumentos, capture_output=True, text=True)
    except FileNotFoundError:
        return 127, "", f"no se encontro el binario {argumentos[0]}"
    return r.returncode, r.stdout, r.stderr


def configuracion():
    codigo, salida, _ = correr([BINARIO, "compose", "config", "--format", "json"])
    if codigo != 0:
        return None
    try:
        datos = json.loads(salida)
    except json.JSONDecodeError:
        return None
    return datos if isinstance(datos, dict) else None


def composicion_valida():
    datos = configuracion()
    if datos is None:
        return False, "docker compose config no pudo leer compose.yaml"
    servicios = datos.get("services") or {}
    if len(servicios) < 2:
        return False, f"hay {len(servicios)} servicio(s) y se piden 2"
    con_latest = [n for n, s in servicios.items() if s.get("image", "").endswith(":latest")]
    if con_latest:
        return False, f"imagen con latest en: {con_latest}"
    dependencias = [n for n, s in servicios.items() if "depends_on" in s]
    if not dependencias:
        return False, "ningun servicio declara depends_on"
    return True, f"servicios {sorted(servicios)} con depends_on"


def readme_con_secciones():
    texto = leer(RUTA_README)
    if texto is None:
        return False, "no existe README.md"
    titulos = re.findall(r"^## (.+)$", texto, re.MULTILINE)
    faltan = [s for s in SECCIONES if s not in titulos]
    if faltan:
        return False, f"faltan secciones: {faltan}"
    return True, f"las {len(SECCIONES)} secciones estan"


def variables_documentadas():
    ejemplo, readme = leer(RUTA_EJEMPLO), leer(RUTA_README)
    if ejemplo is None or readme is None:
        return False, "falta .env.example o README.md"
    nombres = re.findall(r"^([A-Z][A-Z0-9_]*)=", ejemplo, re.MULTILINE)
    sin_doc = [n for n in nombres if not re.search(rf"(?<![A-Z0-9_]){n}(?![A-Z0-9_])", readme)]
    if sin_doc:
        return False, f"variables sin explicar en el README: {sin_doc}"
    return True, f"el README explica {nombres}"


PATRON_ARCHIVO = re.compile(
    rf"(?<![\w/.-])((?:[\w.-]+/)*(?:[\w.-]+\.(?:{EXTENSIONES})|Dockerfile))(?![\w/-])"
)


def archivos_citados(texto):
    """Rutas relativas de archivo que el texto nombra (sin direcciones web ni rutas absolutas)."""
    sin_urls = re.sub(r"https?://\S+", " ", texto)
    return sorted(set(PATRON_ARCHIVO.findall(sin_urls)))


def archivos_existentes():
    readme = leer(RUTA_README)
    if readme is None:
        return False, "no existe README.md"
    citados = archivos_citados(readme)
    faltan = [a for a in citados if not Path(a).exists()]
    if faltan:
        return False, f"el README cita archivos que no existen: {faltan}"
    return True, f"existen los {len(citados)} archivos que cita"


def puertos_publicados(datos):
    """Pares (direccion, puerto) publicados por la composicion, ordenados."""
    pares = set()
    for servicio in (datos.get("services") or {}).values():
        for puerto in servicio.get("ports") or []:
            if isinstance(puerto, dict) and puerto.get("published"):
                pares.add((puerto.get("host_ip") or "", str(puerto["published"])))
    return sorted(pares, key=lambda p: (int(p[1]) if p[1].isdigit() else 0, p[0]))


def patron_puerto(ip, puerto):
    """ip:puerto (o :puerto sin direccion) sin digitos pegados: 127.0.0.1:80001 no documenta el 8000."""
    base = re.escape(f"{ip}:{puerto}" if ip else f":{puerto}")
    return (r"(?<![\w.])" if ip else "") + base + r"(?!\d)"


def puertos_documentados():
    datos, readme = configuracion(), leer(RUTA_README)
    if datos is None or readme is None:
        return False, "falta la composicion o README.md"
    pares = puertos_publicados(datos)
    if not pares:
        return False, "la composicion no publica ningun puerto"
    sin_doc = [p for ip, p in pares if not re.search(patron_puerto(ip, p), readme)]
    if sin_doc:
        return False, f"puertos sin documentar: {sin_doc}"
    return True, f"el README documenta los puertos {[p for _, p in pares]}"


def revision_valida():
    texto = leer(RUTA_REVISION)
    if texto is None:
        return False, f"no existe {RUTA_REVISION}"
    errores = []
    for campo in ("Revisor", "Repositorio revisado", "Fecha"):
        if not re.search(rf"^{campo}: .+$", texto, re.MULTILINE):
            errores.append(f"falta '{campo}:'")
    if FRASE_UNICAMENTE not in texto:
        errores.append(f"falta '{FRASE_UNICAMENTE}'")
    estados = {}
    for c in CRITERIOS:
        m = re.search(rf"^- {c} \(.+\): (\w+) - .+$", texto, re.MULTILINE)
        if not m or m.group(1) not in ESTADOS:
            errores.append(f"{c} sin resultado PASA o FALLA")
        else:
            estados[c] = m.group(1)
    hallazgos = re.findall(r"^- Hallazgo \d+ \((VC-\d)\): .+\n  Decisión: (\w+) - .+$", texto, re.MULTILINE)
    for _, decision in hallazgos:
        if decision not in DECISIONES:
            errores.append(f"decision invalida: {decision}")
    citados = {c for c, _ in hallazgos}
    for c, estado in estados.items():
        if estado == "FALLA" and c not in citados:
            errores.append(f"{c} falla y no tiene hallazgo")
    if not hallazgos and not re.search(r"^Sin hallazgos\s*$", texto, re.MULTILINE):
        errores.append("sin hallazgos ni la frase 'Sin hallazgos'")
    if errores:
        return False, "; ".join(errores)
    return True, f"{len(estados)} criterios y {len(hallazgos)} hallazgos"


def sin_secretos():
    codigo, salida, _ = correr([sys.executable, "buscar_secretos.py", IMAGEN_API])
    lineas = [ln for ln in salida.splitlines() if ln.strip()]
    ultima = lineas[-1] if lineas else "buscar_secretos.py fallo"
    if codigo == 0 and ultima == RESUMEN_LIMPIO:
        return True, ultima
    if codigo == 0 and "omitida" in ultima:
        return False, f"{ultima}: SEC-5 no se reviso, construye {IMAGEN_API} con docker compose build"
    return False, f"{ultima} (se exige 5 de 5 con la imagen {IMAGEN_API})"


COMPROBACIONES = [
    ("ENT-1", "composicion con dos servicios", composicion_valida),
    ("ENT-2", "README con las secciones", readme_con_secciones),
    ("ENT-3", "variables explicadas", variables_documentadas),
    ("ENT-4", "archivos citados existen", archivos_existentes),
    ("ENT-5", "puertos documentados", puertos_documentados),
    ("ENT-6", "verificacion cruzada registrada", revision_valida),
    ("ENT-7", "sin secretos", sin_secretos),
]


def ejecutar():
    cumplidas = 0
    for id_, descripcion, prueba in COMPROBACIONES:
        try:
            ok, evidencia = prueba()
        except Exception as error:
            ok, evidencia = False, f"error: {error!r}"
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
    total = len(COMPROBACIONES)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return cumplidas == total


def main(argv):
    if argv:
        print("uso: python verificar_entrega.py")
        return 2
    return 0 if ejecutar() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
