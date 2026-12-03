"""Revisa un Dockerfile contra las reglas DF-1 a DF-7 sin construir la imagen ni usar red.

    python verificar_dockerfile.py [ruta/al/Dockerfile]     # Dockerfile por omision

El .dockerignore se busca junto al Dockerfile. Sale con 0 si cumple todas las reglas y con 1 si falla alguna.
"""
import fnmatch
import os
import re
import sys

NOMBRE_SECRETO = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|CREDENTIAL", re.IGNORECASE)
VALOR_SECRETO = re.compile(r"sk-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{12,}")
ESCUCHA_AFUERA = re.compile(r"--host\W+0\.0\.0\.0(?![\d.])")
IGNORAR_MINIMO = (".env", ".git", ".venv", "vectorstore")


def leer(ruta):
    try:
        with open(ruta, encoding="utf-8") as archivo:
            return archivo.read()
    except FileNotFoundError:
        return None


def instrucciones(texto):
    """Devuelve [(INSTRUCCION, argumentos)]: une las lineas con barra final y descarta comentarios y lineas vacias."""
    resultado = []
    actual = ""
    for cruda in texto.splitlines():
        linea = cruda.strip()
        if not actual and (not linea or linea.startswith("#")):
            continue
        if actual and linea.startswith("#"):
            continue
        if linea.endswith("\\"):
            actual += linea[:-1].strip() + " "
            continue
        actual += linea
        nombre, _, resto = actual.strip().partition(" ")
        resultado.append((nombre.upper(), resto.strip()))
        actual = ""
    if actual.strip():
        nombre, _, resto = actual.strip().partition(" ")
        resultado.append((nombre.upper(), resto.strip()))
    return resultado


def _etapas(ins):
    """Para cada FROM devuelve (imagen, alias en minusculas o None), sin las opciones --platform=..."""
    desde = []
    for nombre, resto in ins:
        if nombre != "FROM":
            continue
        partes = [p for p in resto.split() if not p.startswith("--")]
        if not partes:
            continue
        alias = partes[2].lower() if len(partes) >= 3 and partes[1].upper() == "AS" else None
        desde.append((partes[0], alias))
    return desde


def base_fija(ins):
    desde = _etapas(ins)
    if not desde:
        return False, "no hay instruccion FROM"
    alias_previos = set()
    for imagen, alias in desde:
        if imagen.lower() not in alias_previos and imagen.lower() != "scratch":
            nombre = imagen.split("@", 1)[0]
            etiqueta = nombre.rpartition(":")[2] if ":" in nombre.rpartition("/")[2] else ""
            if "@sha256:" not in imagen and (not etiqueta or etiqueta == "latest"):
                return False, f"{imagen} no fija una version"
        if alias:
            alias_previos.add(alias)
    return True, "imagen base " + ", ".join(imagen for imagen, _ in desde)


def dependencias_antes(ins):
    pos = {"req": None, "pip": None, "codigo": None}
    for i, (nombre, resto) in enumerate(ins):
        if nombre == "COPY" and "requirements" in resto:
            clave = "req"
        elif nombre == "RUN" and "pip install" in resto:
            clave = "pip"
        elif nombre in ("COPY", "ADD"):
            clave = "codigo"
        else:
            continue
        if pos[clave] is None:
            pos[clave] = i
    if pos["pip"] is None:
        return False, "no hay RUN pip install"
    if pos["codigo"] is not None and pos["codigo"] < pos["pip"]:
        return False, "se copia el codigo antes de instalar librerias"
    if pos["req"] is None or pos["req"] > pos["pip"]:
        return False, "requirements.txt no se copia antes de pip"
    return True, "requirements, pip install y despues el codigo"


def escucha_afuera(ins):
    """El comando que realmente corre (ultimo ENTRYPOINT mas ultimo CMD) debe pasar --host 0.0.0.0."""
    ultimo = {}
    for nombre, resto in ins:
        if nombre in ("CMD", "ENTRYPOINT"):
            ultimo[nombre] = resto
    comando = " ".join(ultimo[n] for n in ("ENTRYPOINT", "CMD") if n in ultimo)
    if ESCUCHA_AFUERA.search(comando):
        return True, "el comando escucha en 0.0.0.0"
    return False, "el comando final no pasa --host 0.0.0.0"


def usuario_comun(ins):
    usuarios = [r.split()[0] for n, r in ins if n == "USER" and r.split()]
    if not usuarios:
        return False, "no hay USER: corre como root"
    cuenta = usuarios[-1].split(":")[0]
    if cuenta in ("root", "0"):
        return False, "el ultimo USER es root"
    return True, f"corre como {usuarios[-1]}"


def _pares_env(resto):
    """Devuelve [(nombre, valor)] de un ENV o ARG, con la forma NOMBRE=valor (varios) o NOMBRE valor."""
    if "=" in resto.split(" ", 1)[0]:
        pares = re.findall(r"([^\s=]+)=(\"[^\"]*\"|'[^']*'|\S*)", resto)
        return [(n, v.strip("\"'")) for n, v in pares]
    nombre, _, valor = resto.partition(" ")
    return [(nombre, valor.strip().strip("\"'"))]


def sin_secretos(ins):
    problemas = []
    for nombre, resto in ins:
        if nombre in ("ENV", "ARG"):
            for clave, valor in _pares_env(resto):
                if NOMBRE_SECRETO.search(clave):
                    problemas.append(f"nombre {clave}")
                elif VALOR_SECRETO.search(valor):
                    problemas.append(f"valor con forma de clave en {clave}")
        elif nombre in ("COPY", "ADD"):
            fuentes = [p for p in resto.split() if not p.startswith("--")][:-1]
            for fuente in fuentes:
                if os.path.basename(fuente.rstrip("/")).startswith(".env"):
                    problemas.append(f"copia {fuente}")
    if problemas:
        return False, f"secretos en la imagen: {problemas}"
    return True, "ningun ENV, ARG ni COPY de secretos"


def _cubre(patrones, entrada):
    """Aplica un .dockerignore en orden: el ultimo patron que casa decide (! reincluye)."""
    ignorada = False
    for patron in patrones:
        negado = patron.startswith("!")
        base = patron[1:] if negado else patron
        base = base.lstrip("/").removeprefix("**/").rstrip("/")
        if fnmatch.fnmatchcase(entrada, base):
            ignorada = not negado
    return ignorada


def ignora_lo_sensible(_, carpeta="."):
    texto = leer(os.path.join(carpeta, ".dockerignore"))
    if texto is None:
        return False, "no existe .dockerignore"
    patrones = [ln.strip() for ln in texto.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    faltan = [e for e in IGNORAR_MINIMO if not _cubre(patrones, e)]
    if faltan:
        return False, f"el .dockerignore no excluye {faltan}"
    return True, "excluye " + ", ".join(IGNORAR_MINIMO)


def con_salud(ins):
    ok = any(n == "HEALTHCHECK" and not r.upper().startswith("NONE") for n, r in ins)
    return ok, "HEALTHCHECK declarado" if ok else "falta HEALTHCHECK"


COMPROBACIONES = [
    ("DF-1", "imagen base con version fija", base_fija),
    ("DF-2", "dependencias antes del codigo", dependencias_antes),
    ("DF-3", "el servicio escucha hacia afuera", escucha_afuera),
    ("DF-4", "usuario sin privilegios", usuario_comun),
    ("DF-5", "sin secretos en la imagen", sin_secretos),
    ("DF-6", ".dockerignore con lo sensible", ignora_lo_sensible),
    ("DF-7", "comprobacion de salud", con_salud),
]


def ejecutar(ruta):
    texto = leer(ruta)
    if texto is None:
        print(f"No se encontro {ruta}.")
        return False
    ins = instrucciones(texto)
    carpeta = os.path.dirname(os.path.abspath(ruta))
    cumplidas = 0
    for id_, descripcion, prueba in COMPROBACIONES:
        ok, evidencia = prueba(ins, carpeta) if prueba is ignora_lo_sensible else prueba(ins)
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
    print(f"\n{cumplidas} de {len(COMPROBACIONES)} reglas cumplidas")
    return cumplidas == len(COMPROBACIONES)


if __name__ == "__main__":
    ruta = sys.argv[1] if len(sys.argv) > 1 else "Dockerfile"
    sys.exit(0 if ejecutar(ruta) else 1)
