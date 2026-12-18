"""Calcula el puntaje del Gate 3 con la evidencia del proyecto.

Uso:
    python verificar_gate3.py                # sin Docker: provisional
    python verificar_gate3.py --con-docker   # tambien lo que vive en
                                             # los contenedores
    python verificar_gate3.py --escribir     # guarda docs/gate3.md
Se ejecuta desde la raiz del repositorio, con todo lo importante guardado
en git (la prueba en frio clona el repositorio). Con --con-docker, el
propio verificador maneja los contenedores con `docker compose` y la
composicion simulada (COMPOSE_FILE=compose.yaml:compose.simulado.yaml, si
no la definiste): parte con todo apagado (la prueba en frio y la demo
necesitan los puertos 8000 y 8081), la fuente "stack" levanta y apaga la
solucion, y se vuelve a levantar para "ejecucion" y "registro". Al
terminar deja todo apagado. Con Podman, apunta DOCKER_HOST al socket de
`podman system service`.

Adaptado de la clase 35: las fuentes son las de este repositorio (los
verificadores se ejecutan con PYTHONPATH=src:. y sin DOCKER_BIN), una
fuente que informa una comprobacion omitida no la cuenta como fallo, y el
informe dice con que motor de contenedores se midio.
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from rubrica_gate3 import (
    CRITERIOS, ENTREGABLES, NO_COMPENSABLES, UMBRAL,
)

INFORME = Path("docs/gate3.md")
TOPE_DE_UNA_FUENTE = 600
PY = sys.executable
IMAGEN = "asistente-vulnerabilidades/api:0.3"
COMPOSE_SIMULADO = "compose.yaml:compose.simulado.yaml"
IA = [
    "test/unit/" + n for n in (
        "test_cadena_tres_pasos.py", "test_fundamentacion.py",
        "test_modelo_langchain.py", "test_recuperacion.py",
        "test_orquestacion.py", "test_servicio_rag.py",
    )
]
# fuente -> (orden, requiere Docker). Las que requieren Docker van al
# final y en este orden: "stack" construye las imagenes y despues se
# vuelve a levantar la solucion para las demas.
FUENTES = {
    "ficha": ([PY, "verificar_ficha_completa.py"], False),
    "decisiones": ([PY, "verificar_decisiones.py"], False),
    "frio": ([PY, "probar_en_frio.py"], False),
    "demo": ([PY, "ensayo_demo.py"], False),
    "respaldo": ([PY, "ensayo_demo.py", "--comprobar"], False),
    "mitigaciones": ([PY, "verificar_mitigaciones.py"], False),
    "ia": ([PY, "-m", "pytest", "-q", *IA], False),
    "servicio": ([PY, "verificar_servicio.py"], False),
    "api_md": ([PY, "generar_api_md.py", "--comprobar"], False),
    "dockerfile": ([PY, "verificar_dockerfile.py"], False),
    "pytest": ([PY, "-m", "pytest", "-q"], False),
    "matriz": ([PY, "verificar_matriz.py"], False),
    "parciales": ([PY, "verificar_parciales.py"], False),
    "riesgos": ([PY, "verificar_riesgos.py"], False),
    "secretos": ([PY, "buscar_secretos.py"], False),
    "readme": ([PY, "verificar_readme.py"], False),
    "transferencia": ([PY, "verificar_transferencia.py"], False),
    "guion": ([PY, "medir_guion.py"], False),
    "stack": ([PY, "verificar_stack.py"], True),
    "compose": ([PY, "verificar_entrega.py"], True),
    "ejecucion": ([PY, "verificar_ejecucion.py"], True),
    "registro": ([PY, "verificar_registro.py"], True),
    "imagen": ([PY, "buscar_secretos.py", IMAGEN], True),
}
LIMITES_DEL_INFORME = [
    "Que la presentacion se haya construido: solo se mide el guion.",
    "Que el tiempo de la demo sea el de una persona real: es una "
    "estimacion con 130 palabras por minuto.",
    "Que los criterios no compensables sean los definitivos: son una "
    "propuesta del equipo de diseno instruccional que el validador "
    "debe confirmar.",
    "Lo que solo confirma el evaluador (ver la seccion anterior).",
    "Lo que viva en los contenedores, si el modo fue sin Docker.",
    "Que una persona haya hecho la prueba de transferencia: la unica "
    "pasada fue de un agente de QA y TRA-2 falla a proposito, asi que "
    "la fuente transferencia no llega al total.",
]
CUMPLIDAS = re.compile(
    r"(\d+) de (\d+) (?:comprobaciones|reglas|pasos)"
    r"(?:[^\n(]*\((?:[^)]*?)(\d+) omitidas?)?"
)


def cifras_de_pytest(salida):
    cuentas = {}
    for clave in ("passed", "failed", "error"):
        hallados = re.findall(rf"(\d+) {clave}", salida)
        cuentas[clave] = sum(int(n) for n in hallados)
    return cuentas["passed"], sum(cuentas.values())


def leer_cifras(salida, codigo, es_pytest=False):
    """(cumplidas, total) de lo que imprime un verificador.

    Una comprobacion que el propio verificador marca como omitida no
    cuenta ni como cumplida ni como fallo: sale del total.
    """
    if es_pytest:
        cumplidas, total = cifras_de_pytest(salida)
        if total:
            return cumplidas, total
    vistas = CUMPLIDAS.findall(salida)
    if vistas:
        cumplidas, total, omitidas = vistas[-1]
        cumplidas, total = int(cumplidas), int(total) - int(omitidas or 0)
        if codigo != 0 and cumplidas == total:
            total += 1  # algo fallo despues de la cuenta
        return cumplidas, total
    return (1, 1) if codigo == 0 else (0, 1)


def primera_causa(salida, codigo):
    """La primera linea que explica un fallo, ya sin sangrias."""
    lineas = salida.splitlines()
    for i, linea in enumerate(lineas):
        if linea.startswith(("FALLA", "FAILED")):
            causa = [linea.split(" ", 1)[1].strip()]
            for siguiente in lineas[i + 1:]:
                if not siguiente.startswith("      "):
                    break
                causa.append(siguiente.strip())
            return " ".join(causa)
    utiles = [l.strip() for l in lineas if l.strip()]
    return utiles[-1] if codigo != 0 and utiles else ""


def entorno_de_las_fuentes(con_docker):
    """PYTHONPATH como en el README, sin DOCKER_BIN (el binario va por
    DOCKER_HOST) y, con Docker, la composicion simulada."""
    entorno = {
        k: v for k, v in os.environ.items() if k != "DOCKER_BIN"
    }
    entorno["PYTHONPATH"] = "src:."
    entorno["PYTHONUTF8"] = "1"
    if con_docker:
        entorno.setdefault("COMPOSE_FILE", COMPOSE_SIMULADO)
    return entorno


def correr_fuente(nombre, con_docker=False):
    """(cumplidas, total, causa del primer fallo o cadena vacia)."""
    orden, _ = FUENTES[nombre]
    try:
        r = subprocess.run(
            orden, capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=entorno_de_las_fuentes(con_docker),
            timeout=TOPE_DE_UNA_FUENTE,
        )
    except subprocess.TimeoutExpired:
        return 0, 1, f"tardo mas de {TOPE_DE_UNA_FUENTE} s"
    salida = r.stdout + r.stderr
    cumplidas, total = leer_cifras(
        salida, r.returncode, "pytest" in orden
    )
    causa = primera_causa(salida, r.returncode)
    return cumplidas, total, causa if cumplidas != total else ""


def puntuar(resultados):
    """[(criterio, puntos, evidencia)] con la media por fuente."""
    filas = []
    for c in CRITERIOS:
        usadas = [f for f in c["fuentes"] if f in resultados]
        if not usadas:
            filas.append((c, 0.0, "sin evidencia"))
            continue
        fracciones = [
            resultados[f][0] / resultados[f][1] for f in usadas
        ]
        puntos = c["peso"] * sum(fracciones) / len(fracciones)
        evidencia = ", ".join(
            f"{f} {resultados[f][0]}/{resultados[f][1]}"
            for f in usadas
        )
        filas.append((c, puntos, evidencia))
    return filas


def no_compensables_que_fallan(resultados):
    fallan = []
    for nc in NO_COMPENSABLES:
        if not nc["fuentes"]:
            continue  # solo lo confirma el evaluador
        usadas = [f for f in nc["fuentes"] if f in resultados]
        rotas = [
            f for f in usadas if resultados[f][0] != resultados[f][1]
        ]
        if not usadas:
            fallan.append((nc, "sin evidencia"))
        elif rotas:
            fallan.append((nc, "falla " + ", ".join(rotas)))
    return fallan


def decidir(puntaje, fallan, omitidas):
    if fallan:
        return "NO APRUEBA", "un criterio no compensable falla"
    if puntaje < UMBRAL:
        return "NO APRUEBA", f"el puntaje no llega a {UMBRAL}"
    if omitidas:
        return "PROVISIONAL", (
            "faltan las comprobaciones con Docker: "
            + ", ".join(omitidas)
        )
    return "APRUEBA", f"puntaje de al menos {UMBRAL} y nada que falle"


def nota(puntaje):
    """Nota de 1,0 a 7,0 con 60 % de exigencia: UMBRAL puntos dan 4,0."""
    if puntaje < UMBRAL:
        return 1.0 + 3.0 * puntaje / UMBRAL
    return 4.0 + 3.0 * (puntaje - UMBRAL) / (100 - UMBRAL)


def confirma_el_evaluador():
    """[(id, que confirma)] de lo que ningun programa puede comprobar."""
    return [
        (nc["id"], nc["evaluador"])
        for nc in NO_COMPENSABLES if "evaluador" in nc
    ]


def entregables_que_faltan():
    faltan = []
    for nombre, archivos in ENTREGABLES:
        ausentes = [a for a in archivos if not Path(a).is_file()]
        if ausentes:
            faltan.append((nombre, ausentes))
    return faltan


def huella(resultados):
    texto = json.dumps(resultados, sort_keys=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:12]


def motor_de_contenedores():
    host = os.environ.get("DOCKER_HOST")
    return f"DOCKER_HOST={host}" if host else "docker del sistema"


def informe(modo, resultados, filas, puntaje, fallan, veredicto):
    rotos = {nc["id"]: motivo for nc, motivo in fallan}
    lineas = [
        "# Informe del Gate 3", "",
        f"Fecha: {datetime.date.today().isoformat()}",
        f"Modo: {modo}",
    ]
    if modo == "con Docker":
        lineas.append(f"Contenedores: {motor_de_contenedores()}")
    lineas += [
        f"Huella de la evidencia: {huella(resultados)}",
        f"Puntaje: {puntaje:.1f} de 100 (umbral {UMBRAL})",
        f"Nota: {nota(puntaje):.1f} (escala 1 a 7; {UMBRAL} puntos "
        "dan 4.0)",
        f"Resultado: {veredicto[0]}", "",
        "## Criterios", "",
        "| ID | Criterio | Peso | Puntos | Evidencia |",
        "|----|----------|------|--------|-----------|",
    ]
    for c, puntos, evidencia in filas:
        lineas.append(
            f"| {c['id']} | {c['nombre']} | {c['peso']} | "
            f"{puntos:.1f} | {evidencia} |"
        )
    lineas += [
        "", "## No compensables", "",
        "| ID | Criterio | Estado |",
        "|----|----------|--------|",
    ]
    for nc in NO_COMPENSABLES:
        sin_programa = "cumple" if nc["fuentes"] else "lo confirma el evaluador"
        estado = rotos.get(nc["id"], sin_programa)
        lineas.append(f"| {nc['id']} | {nc['nombre']} | {estado} |")
    lineas += [
        "", "## Lo que confirma el evaluador", "",
        "| ID | Que confirma |",
        "|----|--------------|",
    ]
    for id_, que in confirma_el_evaluador():
        lineas.append(f"| {id_} | {que} |")
    lineas += [
        "", "## Entregables", "",
        "| Entregable | Archivos |",
        "|------------|----------|",
    ]
    for nombre, archivos in ENTREGABLES:
        lineas.append(f"| {nombre} | {', '.join(archivos)} |")
    lineas += ["", "## Lo que este informe no demuestra", ""]
    lineas += [f"- {limite}" for limite in LIMITES_DEL_INFORME]
    return "\n".join(lineas) + "\n"


def imprimir(marca, nombre, detalle):
    linea = f"{marca} {nombre} {detalle}"
    print(textwrap.fill(linea, 70, subsequent_indent="      "))


def bajar():
    subprocess.run(
        ["docker", "compose", "down"], capture_output=True,
        text=True, encoding="utf-8", errors="replace",
        env=entorno_de_las_fuentes(True),
    )


def levantar():
    """Vuelve a levantar la solucion; devuelve la causa si no pudo."""
    r = subprocess.run(
        ["docker", "compose", "up", "-d", "--build", "--wait",
         "--wait-timeout", "120"],
        capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=entorno_de_las_fuentes(True),
    )
    if r.returncode == 0:
        return ""
    lineas = [x for x in (r.stdout + r.stderr).splitlines() if x.strip()]
    return lineas[-1][:150] if lineas else "sin mensaje"


def correr_todas(con_docker):
    resultados, omitidas = {}, []
    if con_docker:
        bajar()
    try:
        _correr(con_docker, resultados, omitidas)
    finally:
        if con_docker:
            bajar()
    return resultados, omitidas


def _correr(con_docker, resultados, omitidas):
    for nombre, (_, docker) in FUENTES.items():
        if docker and not con_docker:
            omitidas.append(nombre)
            imprimir("OMITE", nombre, "-> requiere Docker")
            continue
        cumplidas, total, causa = correr_fuente(nombre, con_docker)
        resultados[nombre] = (cumplidas, total)
        marca = "PASA " if cumplidas == total else "FALLA"
        detalle = f"-> {cumplidas} de {total}"
        if causa:
            detalle += f": {causa}"
        imprimir(marca, nombre, detalle)
        if con_docker and nombre == "stack":
            causa = levantar()
            if causa:
                imprimir("FALLA", "levantar", "-> " + causa)


def main(argumentos):
    # La consola de Windows no escribe todos los caracteres.
    try:
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass
    con_docker = "--con-docker" in argumentos
    faltan = entregables_que_faltan()
    if faltan:
        for nombre, ausentes in faltan:
            imprimir("FALTA", nombre, "-> " + ", ".join(ausentes))
        print(f"\n{len(faltan)} de {len(ENTREGABLES)} entregables "
              "incompletos: no hay nada que evaluar")
        return 1
    resultados, omitidas = correr_todas(con_docker)
    filas = puntuar(resultados)
    puntaje = sum(p for _, p, _ in filas)
    print()
    for c, puntos, _ in filas:
        print(f"{c['id']} {c['nombre']:<40} "
              f"{puntos:>4.1f} / {c['peso']}")
    print(f"\nPuntaje: {puntaje:.1f} de 100 (umbral {UMBRAL})")
    print(f"Nota: {nota(puntaje):.1f} (escala 1 a 7; {UMBRAL} puntos "
          "dan 4.0)")
    fallan = no_compensables_que_fallan(resultados)
    rotos = {nc["id"]: motivo for nc, motivo in fallan}
    for nc in NO_COMPENSABLES:
        if not nc["fuentes"]:
            continue
        motivo = rotos.get(nc["id"])
        detalle = nc["nombre"] + (f" -> {motivo}" if motivo else "")
        imprimir("FALLA" if motivo else "PASA ", nc["id"], detalle)
    for id_, que in confirma_el_evaluador():
        imprimir("EVALUA", id_, "-> " + que)
    veredicto = decidir(puntaje, fallan, omitidas)
    print()
    imprimir("Resultado:", veredicto[0], f"({veredicto[1]})")
    if "--escribir" in argumentos:
        modo = "con Docker" if con_docker else "sin Docker"
        texto = informe(
            modo, resultados, filas, puntaje, fallan, veredicto
        )
        INFORME.write_text(texto, encoding="utf-8")
        print(f"escrito {INFORME}")
    return {"APRUEBA": 0, "PROVISIONAL": 2}.get(veredicto[0], 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
