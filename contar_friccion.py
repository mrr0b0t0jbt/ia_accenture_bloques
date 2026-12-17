"""Cuenta las fricciones del diario por seccion del README.

Uso:
    python contar_friccion.py
    python contar_friccion.py --readme README.md
Con --readme comprueba que el README tenga cada seccion que el
diario pide. Se ejecuta desde la raiz del repositorio.

Desvio respecto de la clase: secciones() ignora las lineas que empiezan con
almohadilla dentro de un bloque de codigo (un comentario de shell no es un
titulo); sin eso la seccion de configuracion se cortaba en el primer
comentario del bloque de comandos.
"""

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

DIARIO = Path("docs/diario_de_friccion.md")
VALLA = chr(96) * 3


def normal(texto):
    base = unicodedata.normalize("NFKD", texto).casefold()
    return "".join(c for c in base if not unicodedata.combining(c))


def secciones(texto):
    """Devuelve {titulo normalizado: cuerpo} de los encabezados de nivel 1 a 3."""
    resultado, titulo, cuerpo, en_bloque = {}, None, [], False
    for linea in texto.splitlines():
        if linea.lstrip().startswith(VALLA):
            en_bloque = not en_bloque
            cuerpo.append(linea)
            continue
        encabezado = None if en_bloque else re.match(r"^(#{1,3}) +(.+)$", linea)
        if encabezado:
            if titulo is not None:
                resultado[titulo] = "\n".join(cuerpo) + "\n"
            titulo, cuerpo = normal(encabezado.group(2)), []
        else:
            cuerpo.append(linea)
    if titulo is not None:
        resultado[titulo] = "\n".join(cuerpo) + "\n"
    return resultado


def leer_diario(ruta=DIARIO):
    """Devuelve la seccion de cada fila numerada de la tabla."""
    filas = []
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas) == 4 and celdas[0].isdigit():
            filas.append(celdas[3])
    return filas


def falta_en(readme, seccion):
    partes = secciones(Path(readme).read_text(encoding="utf-8"))
    if normal(seccion) == "descripcion":
        primero = next(iter(partes.values()), "")
        return len([ln for ln in primero.splitlines() if ln.strip()]) < 3
    return not any(normal(seccion) in t for t in partes)


def main(argumentos, diario=DIARIO):
    filas = leer_diario(diario)
    cuentas = Counter(filas)
    orden = sorted(cuentas.items(), key=lambda x: (-x[1], x[0]))
    for seccion, n in orden:
        print(f"{seccion:<22}{n}")
    print(f"\n{len(filas)} fricciones en {len(cuentas)} secciones")
    if "--readme" not in argumentos:
        return 0
    readme = Path(argumentos[argumentos.index("--readme") + 1])
    faltan = [s for s in cuentas if falta_en(readme, s)]
    for s in faltan:
        print(f"FALTA la seccion {s}")
    if faltan:
        return 1
    print(f"{readme} tiene las {len(cuentas)} secciones del diario")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
