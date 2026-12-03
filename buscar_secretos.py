"""Busca secretos en los archivos del repositorio, en .env y .env.example y en una imagen (Bloque 38).

    python buscar_secretos.py [imagen]     # DOCKER_BIN elige el binario (docker por omision, o /usr/sbin/podman)

SEC-1 a SEC-5: archivos sin valores con forma de secreto, .env ignorado por git, .env no versionado, .env.example sin
secretos e imagen sin valores en su entorno ni en su historial (sin imagen, SEC-5 se omite). Nunca imprime un valor
completo: solo tres caracteres y asteriscos. Es una red de seguridad, no un sustituto de revisar el diff antes del commit.
Sale con 0 si cumple las cinco y con 1 si falla alguna.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

CLAVE_GOOGLE = re.compile(r"AIza[0-9A-Za-z_\-]{35}")
CLAVE_ANTHROPIC = re.compile(r"sk-ant-[0-9A-Za-z_\-]{20,}")
CLAVES_CON_FORMA = (CLAVE_GOOGLE, CLAVE_ANTHROPIC)
NOMBRE = r"(?<![A-Za-z0-9_])[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*"
NOMBRE_SECRETO = re.compile(rf"^{NOMBRE}$")
# valor "con forma de valor": no vacio, sin $ ni < { (referencias), al menos 6 caracteres
VALOR = r"[^\s'\"$<{=][^\s'\"]{5,}"
ASIGNACION = re.compile(rf"{NOMBRE}\s*[=:]\s*['\"]?({VALOR})")
ASIGNACION_PY = re.compile(rf"{NOMBRE}\s*=\s*['\"]({VALOR})['\"]")

# Variables que la imagen base python:*-slim declara y que son publicas
# (huella GPG de los mantenedores de CPython), no un secreto.
PUBLICOS_IMAGEN_BASE = ("GPG_KEY",)

EXCLUIR_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".worktrees", ".pytest_cache", "vectorstore"}
EXCLUIR_NOMBRES = {".env"}
MAX_BYTES = 1_000_000


def ocultar(valor):
    return valor[:3] + "***"


def archivos():
    """Archivos de texto del repositorio, sin el .env (lugar legitimo de los valores)."""
    codigo, listado = git("ls-files", "-co", "--exclude-standard")
    if codigo == 0:
        rutas = [Path(p) for p in listado.splitlines() if p]
    else:
        rutas = [p for p in Path(".").rglob("*") if p.is_file()]
    for ruta in rutas:
        if set(ruta.parts) & EXCLUIR_DIRS or ruta.name in EXCLUIR_NOMBRES:
            continue
        try:
            if not ruta.is_file() or ruta.stat().st_size > MAX_BYTES:
                continue
        except OSError:
            continue
        yield ruta


def buscar_en_archivos():
    hallazgos = []
    for ruta in archivos():
        texto = ruta.read_text(encoding="utf-8", errors="ignore")
        for n, linea in enumerate(texto.splitlines(), start=1):
            for patron in CLAVES_CON_FORMA:
                for m in patron.finditer(linea):
                    hallazgos.append(f"{ruta}:{n} {ocultar(m.group())}")
            regla = ASIGNACION_PY if ruta.suffix == ".py" else ASIGNACION
            for m in regla.finditer(linea):
                hallazgos.append(f"{ruta}:{n} valor {ocultar(m.group(1))}")
    return hallazgos


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def binario():
    return os.environ.get("DOCKER_BIN", "docker")


def docker_salida(*args):
    r = subprocess.run([binario(), *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def archivos_limpios():
    hallazgos = buscar_en_archivos()
    if hallazgos:
        return False, f"{len(hallazgos)} hallazgos: {hallazgos[:3]}"
    return True, "ningun valor con forma de secreto"


def env_ignorado():
    codigo, _ = git("check-ignore", "-q", ".env")
    return codigo == 0, ".env figura en .gitignore"


def env_no_versionado():
    _, listado = git("ls-files", ".env")
    return listado == "", "git no sigue el archivo .env"


def ejemplo_sin_valores():
    ruta = Path(".env.example")
    if not ruta.exists():
        return False, "no existe .env.example"
    con_valor = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        nombre, _, valor = linea.partition("=")
        if NOMBRE_SECRETO.match(nombre.strip()) and valor.strip():
            con_valor.append(nombre.strip())
    if con_valor:
        return False, f"secretos con valor: {con_valor}"
    return True, ".env.example existe y no trae secretos"


def imagen_limpia(imagen=None):
    if imagen is None:
        if len(sys.argv) < 2:
            return True, "sin imagen indicada: no se reviso"
        imagen = sys.argv[1]
    c1, entorno = docker_salida("image", "inspect", "-f", "{{range .Config.Env}}{{println .}}{{end}}", imagen)
    c2, historial = docker_salida("history", "--no-trunc", "--format", "{{.CreatedBy}}", imagen)
    if c1 != 0 or c2 != 0:
        return False, f"no se pudo inspeccionar {imagen}"
    sospechosos = []
    for linea in (entorno + "\n" + historial).splitlines():
        for m in ASIGNACION.finditer(linea):
            if re.split(r"[\s=:]", m.group(0), maxsplit=1)[0] in PUBLICOS_IMAGEN_BASE:
                continue
            sospechosos.append(ocultar(m.group(1)))
    if sospechosos:
        return False, f"{imagen} guarda {len(sospechosos)} valores"
    return True, f"{imagen} no guarda valores de secretos"


COMPROBACIONES = [
    ("SEC-1", "archivos sin secretos", archivos_limpios),
    ("SEC-2", ".env ignorado por git", env_ignorado),
    ("SEC-3", ".env fuera del repositorio", env_no_versionado),
    ("SEC-4", ".env.example sin secretos", ejemplo_sin_valores),
    ("SEC-5", "imagen sin secretos", imagen_limpia),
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


if __name__ == "__main__":
    sys.exit(0 if ejecutar() else 1)
