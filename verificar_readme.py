"""Verifica que el README sea completo y que no mienta.

Uso:
    python verificar_readme.py
Se ejecuta desde la raiz del repositorio. La regla README-8 ejecuta la
suite completa (python -m pytest -q -x), por eso tarda; el resto es
inmediato.

Desvios respecto de la clase, todos medidos contra este repositorio:
- Las funciones reciben la raiz del proyecto (por omision, el directorio
  actual) para poder probarse sobre un proyecto de mentira.
- README-2 reconoce las lecturas de variables por los ayudantes de
  servicio/config.py (_valor, _estado, _exigir) ademas de environ.get con
  literal, y falla si no encuentra ninguna lectura (una regla ciega no
  comprueba nada).
- README-3 acepta un interprete con ruta (.venv/bin/python) y quita el
  comentario del final de una linea de comandos (un "cp a b  # Linux" no se
  contaba).
- README-4 no trata como ruta una etiqueta de imagen (lleva dos puntos) ni
  el indice vectorstore/, que git ignora y se crea al indexar.
- README-5 entiende los puertos publicados como "127.0.0.1:8000:8000" y
  falla si compose.yaml no publica ninguno.
- README-7 falla con un mensaje claro si el Dockerfile no tiene FROM python.
- La seccion de configuracion se lee con secciones() de contar_friccion,
  que ya no corta en los comentarios de un bloque de codigo.
"""

import re
import subprocess
import sys
import textwrap
from pathlib import Path

import buscar_secretos
from contar_friccion import normal, secciones

README = Path("README.md")
VALLA = chr(96) * 3
COMILLA = chr(96)
SECCIONES = {
    "requisitos": "Requisitos",
    "instalacion": "Instalación",
    "configuracion": "Configuración",
    "arrancar": "Cómo arrancar",
    "comprobar": "Cómo comprobar",
    "pruebas": "Pruebas",
    "decisiones": "Decisiones",
    "limitaciones": "Limitaciones",
    "estructura": "Estructura",
    "problemas": "Problemas frecuentes",
}
MODULOS = {"pytest", "venv", "uvicorn"}
PERMITIDAS = {".env", ".venv", "vectorstore", "vectorstore/"}
EXTENSIONES = (".py", ".md", ".yaml", ".txt", ".png")
LECTURAS = (
    r"environ\.get\(\s*[\"\x27]([A-Z][A-Z0-9_]+)[\"\x27]",
    r"getenv\(\s*[\"\x27]([A-Z][A-Z0-9_]+)[\"\x27]",
    r"environ\[\s*[\"\x27]([A-Z][A-Z0-9_]+)[\"\x27]",
    r"\b_(?:valor|estado|exigir)\(\s*[\"\x27]([A-Z][A-Z0-9_]+)[\"\x27]",
)
TOPE_PRUEBAS = 900


def cuerpo_de(texto, clave):
    for titulo, cuerpo in secciones(texto).items():
        if clave in titulo:
            return cuerpo
    return ""


def candidatos(texto):
    """Comandos del README: lineas de bloques y codigo en linea."""
    comandos = []
    for bloque in re.findall(VALLA + r"[^\n]*\n(.*?)" + VALLA, texto, re.S):
        comandos += [ln.strip() for ln in bloque.splitlines()]
    sin_bloques = re.sub(VALLA + ".*?" + VALLA, "", texto, flags=re.S)
    comandos += re.findall(COMILLA + "([^" + COMILLA + r"\n]+)" + COMILLA, sin_bloques)
    comandos = [re.sub(r"\s+#.*$", "", c) for c in comandos]
    return [c for c in comandos if c and not c.startswith("#")]


def secciones_presentes(texto):
    titulos = list(secciones(texto))
    faltan = [
        nombre for clave, nombre in SECCIONES.items()
        if not any(clave in t for t in titulos)
    ]
    if faltan:
        return False, "faltan las secciones: " + ", ".join(faltan)
    return True, f"{len(SECCIONES)} secciones presentes"


def variables(texto, raiz=Path(".")):
    raiz = Path(raiz)
    declaradas = set(
        re.findall(
            r"^([A-Z][A-Z0-9_]*)=",
            (raiz / ".env.example").read_text(encoding="utf-8"),
            re.M,
        )
    )
    leidas = set()
    for ruta in (raiz / "servicio").glob("*.py"):
        codigo = ruta.read_text(encoding="utf-8")
        for patron in LECTURAS:
            leidas |= set(re.findall(patron, codigo))
    if not declaradas:
        return False, ".env.example no declara ninguna variable"
    if not leidas:
        return False, "no se encontro en servicio/ ninguna lectura de variables de entorno"
    cuerpo = cuerpo_de(texto, "configuracion")
    lineas = {}
    for n in re.findall(COMILLA + "([A-Z][A-Z0-9_]{2,})" + COMILLA, cuerpo):
        lineas[n] = next(
            ln for ln in cuerpo.splitlines() if COMILLA + n + COMILLA in ln
        )
    problemas = []
    for n in sorted(leidas - declaradas):
        problemas.append(f"{n} se lee en el codigo y no esta en .env.example")
    for n in sorted(declaradas - set(lineas)):
        problemas.append(f"{n} no esta documentada en el README")
    for n in sorted(set(lineas) - declaradas):
        problemas.append(f"{n} esta en el README y no existe")
    etiqueta = re.compile(r"\((secreto|configuracion)\)")
    for n, linea in sorted(lineas.items()):
        if not etiqueta.search(normal(linea)):
            problemas.append(f"{n} no dice si es secreto o dato")
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{len(declaradas)} variables, todas documentadas"


def comandos_validos(texto, raiz=Path(".")):
    raiz = Path(raiz)
    problemas, vistos = [], 0
    for c in candidatos(texto):
        m = re.match(r"(?:\S*/)?python3? +(-m +(\w+)|(\S+\.py))", c)
        if m:
            vistos += 1
            if m.group(2) and m.group(2) not in MODULOS:
                problemas.append(f"modulo desconocido: {c}")
            if m.group(3) and not (raiz / m.group(3)).is_file():
                problemas.append(f"no existe {m.group(3)}")
        m = re.match(r"cp +(\S+) +\S+$", c)
        if m:
            vistos += 1
            if not (raiz / m.group(1)).is_file():
                problemas.append(f"no existe {m.group(1)}")
        m = re.match(r"pip install -r +(\S+)", c)
        if m:
            vistos += 1
            if not (raiz / m.group(1)).is_file():
                problemas.append(f"no existe {m.group(1)}")
    if vistos == 0:
        return False, "el README no trae ningun comando que ejecutar"
    if problemas:
        return False, "; ".join(sorted(set(problemas)))
    return True, f"{vistos} comandos apuntan a archivos que existen"


def rutas_validas(texto, raiz=Path(".")):
    raiz = Path(raiz)
    problemas, vistas = [], set()
    for c in re.findall(COMILLA + r"([^" + COMILLA + r"\s]+)" + COMILLA, texto):
        if c.startswith(("/", ".venv")) or c in PERMITIDAS:
            continue
        if ":" in c or re.search(r"[{}*<>=]", c):
            continue
        if "/" in c or c.endswith(EXTENSIONES):
            vistas.add(c)
            if not (raiz / c).exists():
                problemas.append(f"no existe {c}")
    if not vistas:
        return False, "el README no cita ningun archivo del proyecto"
    if problemas:
        return False, "; ".join(sorted(set(problemas)))
    return True, f"{len(vistas)} rutas citadas, todas existen"


def puertos(texto, raiz=Path(".")):
    compose = (Path(raiz) / "compose.yaml").read_text(encoding="utf-8")
    reales = set(re.findall(r"\"(?:[0-9.]+:)?(\d+):\d+\"", compose))
    if not reales:
        return False, "compose.yaml no publica ningun puerto"
    citados = set(re.findall(r"127\.0\.0\.1:(\d+)", texto))
    problemas = []
    for p in sorted(reales - citados):
        problemas.append(f"el puerto {p} de compose.yaml no esta")
    for p in sorted(citados - reales):
        problemas.append(f"el README usa {p} y compose.yaml no")
    if problemas:
        return False, "; ".join(problemas)
    return True, "puertos del README: " + ", ".join(sorted(reales))


def sin_secretos(texto):
    hallazgos = []
    for n, linea in enumerate(texto.splitlines(), start=1):
        if any(p.search(linea) for p in buscar_secretos.CLAVES_CON_FORMA):
            hallazgos.append(f"linea {n}: clave")
        if buscar_secretos.ASIGNACION.search(linea):
            hallazgos.append(f"linea {n}: valor de secreto")
    if hallazgos:
        return False, "; ".join(hallazgos)
    return True, "ninguna clave ni valor de secreto"


def version_de_python(texto, raiz=Path(".")):
    docker = (Path(raiz) / "Dockerfile").read_text(encoding="utf-8")
    m = re.search(r"FROM python:(\d+\.\d+)", docker)
    if not m:
        return False, "el Dockerfile no parte de una imagen python:X.Y"
    imagen = m.group(1)
    citada = re.findall(r"Python (\d+\.\d+)", texto)
    if imagen not in citada:
        dice = ", ".join(citada) or "ninguna"
        return False, f"la imagen usa {imagen}; el README dice {dice}"
    return True, f"el README y la imagen coinciden: Python {imagen}"


def pruebas_ejecutan(texto, raiz=Path(".")):
    if not re.search(r"python3? -m pytest", texto):
        return False, "el README no dice como ejecutar las pruebas"
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x"],
            capture_output=True, text=True, cwd=raiz, timeout=TOPE_PRUEBAS,
        )
    except subprocess.TimeoutExpired:
        return False, f"pytest tardo mas de {TOPE_PRUEBAS} s"
    ultima = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    if r.returncode != 0:
        return False, f"pytest termina con {r.returncode}: {ultima}"
    return True, "el comando de pruebas del README termina bien"


def main(raiz=Path(".")):
    raiz = Path(raiz)
    texto = (raiz / README).read_text(encoding="utf-8")
    comprobaciones = [
        ("README-1", "secciones", secciones_presentes(texto)),
        ("README-2", "variables", variables(texto, raiz)),
        ("README-3", "comandos", comandos_validos(texto, raiz)),
        ("README-4", "rutas", rutas_validas(texto, raiz)),
        ("README-5", "puertos", puertos(texto, raiz)),
        ("README-6", "secretos", sin_secretos(texto)),
        ("README-7", "version de Python", version_de_python(texto, raiz)),
        ("README-8", "pruebas", pruebas_ejecutan(texto, raiz)),
    ]
    cumplidas = 0
    for id_, nombre, (ok, evidencia) in comprobaciones:
        cumplidas += ok
        marca = "PASA " if ok else "FALLA"
        linea = f"{marca} {id_} {nombre} -> {evidencia}"
        print(textwrap.fill(linea, 70, subsequent_indent="      "))
    total = len(comprobaciones)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return 0 if cumplidas == total else 1


if __name__ == "__main__":
    sys.exit(main())
