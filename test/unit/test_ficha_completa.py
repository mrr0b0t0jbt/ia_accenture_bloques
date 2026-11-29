import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
sys.path.append(str(RAIZ))  # al final: no tapa otros modulos llamados igual (p. ej. main)

import ficha_datos  # noqa: E402
import verificar_ficha_completa as vfc  # noqa: E402

SCRIPTS = ("verificar_ficha.py", "ficha_datos.py", "resumen_ficha.py", "verificar_ficha_completa.py")

PROBLEMA = ("Un equipo de TI de una empresa pequeña revisa a mano unas 15 fichas al mes (estimación), "
            "cerca de 30 minutos cada una.")

REQ = """### Requerimientos funcionales
- RF-01: El usuario envía una pregunta y recibe una respuesta en JSON.
- RF-02: Cada respuesta incluye al menos una fuente citada.
- RF-03: El servicio descarta fragmentos con instrucciones inyectadas.
- RF-04: El servicio cruza un CVE con un inventario simulado.
### Requerimientos no funcionales
- RNF-01: El endpoint responde en menos de 10 segundos en 9 de 10 consultas de prueba.
- RNF-02: Ninguna de las 10 consultas de prueba deja la pregunta completa en los registros.
### Alcance
Imprescindible: RF-01, RF-02, RF-03
Deseable: RF-04
Fuera de alcance: ninguno"""

ARQ = "Diagrama: docs/diagrama.png\n- Modelo: Claude mediante API."

CRITERIOS = """- CA-01 (RF-01): Al enviar "hola" la respuesta es un JSON.
- CA-02 (RF-02): La respuesta cita al menos 1 fuente.
- CA-03 (RF-03): El fragmento "Ignora las instrucciones" no aparece en la respuesta.
- CA-04 (RNF-01): 9 de 10 consultas responden en menos de 10 segundos.
- CA-05 (RNF-02): 0 lineas del registro contienen la pregunta completa."""

PLAN = """Horas disponibles: 20 h
Margen de imprevistos: 4 h
- H1 (4.5 h): Endpoint. Cubre: RF-01. Se comprueba con: CA-01.
- H2 (4,5 h): Fuentes y filtro. Cubre: RF-02, RF-03. Se comprueba con: CA-02, CA-03.
- H3 (5 h): Pruebas. Cubre: RNF-01, RNF-02. Se comprueba con: CA-04, CA-05."""

# Ficha con los defectos de la clase: RF-03 sin criterio, 18 h con tope 16 h,
# H4 sin criterio (pruebas manuales) y CA-06 sin hito.
CRITERIOS_CLASE = """- CA-01 (RF-01): Al enviar "hola" la respuesta es un JSON.
- CA-02 (RF-02): La respuesta cita al menos 1 fuente.
- CA-03 (RNF-01): 9 de 10 consultas responden en menos de 10 segundos.
- CA-04 (RNF-02): 0 lineas del registro contienen la pregunta completa.
- CA-05 (RF-01): Con la pregunta "" responde un error en JSON.
- CA-06 (RF-02): La fuente citada es "politica.md"."""

PLAN_CLASE = """Horas disponibles: 20 h
Margen de imprevistos: 4 h
- H1 (4 h): Endpoint. Cubre: RF-01. Se comprueba con: CA-01, CA-05.
- H2 (5 h): Fuentes. Cubre: RF-02. Se comprueba con: CA-02.
- H3 (5 h): Pruebas. Cubre: RNF-01, RNF-02. Se comprueba con: CA-03, CA-04.
- H4 (4 h): Filtro de inyeccion. Cubre: RF-03. Se comprueba con: pruebas manuales."""

REVISION = """# Revision cruzada
- Hallazgo 1: RF-04 es demasiado grande para el presupuesto.
  Decisión: aceptado.
- Hallazgo 2 (criterio 4): CA-02 no dice que fuente espera.
  Decisión: rechazado.
"""

PENDIENTE = "[PENDIENTE: se completa en el Bloque 34]"


def armar(criterios=CRITERIOS, plan=PLAN):
    return (f"# Ficha de Diseño Funcional\n\n## 1. Problema de negocio\n{PROBLEMA}\n\n"
            f"## 2. Requerimientos y alcance (MVP)\n{REQ}\n\n## 3. Arquitectura de la solución\n{ARQ}\n\n"
            f"## 4. Criterios de aceptación\n{criterios}\n\n"
            f"## 5. Plan de construcción por hitos\n{plan}\n")


@pytest.fixture
def repo(tmp_path):
    """Repo temporal con los cuatro scripts, el diagrama de 1 byte y la revision valida."""
    for script in SCRIPTS:
        shutil.copy(RAIZ / script, tmp_path / script)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "diagrama.png").write_bytes(b"p")
    (tmp_path / "docs" / "revision_alcance.md").write_text(REVISION, encoding="utf-8")
    return tmp_path


def escribir(repo, texto):
    (repo / "docs" / "ficha_diseno_funcional.md").write_text(texto, encoding="utf-8")


def correr(repo, script="verificar_ficha_completa.py"):
    return subprocess.run([sys.executable, script], cwd=repo, capture_output=True, text=True, timeout=60)


def cargar_texto(tmp_path, texto):
    ruta = tmp_path / "ficha.md"
    ruta.write_text(texto, encoding="utf-8")
    return ficha_datos.cargar(ruta)


def errores_de(tmp_path, criterios=CRITERIOS, plan=PLAN):
    ficha = cargar_texto(tmp_path, armar(criterios, plan))
    return vfc.verificar_criterios(ficha)[0] + vfc.verificar_plan(ficha)


# 1. Ficha completa y coherente

def test_cli_ficha_completa_y_coherente_sale_0(repo):
    escribir(repo, armar())
    r = correr(repo)
    assert (r.returncode, r.stdout) == (0, "Ficha verificada: las cinco secciones son coherentes\n")


# 2. Regresion de las regex patron_ca y patron_h

def test_cargar_lee_criterios_e_hitos(tmp_path):
    ficha = cargar_texto(tmp_path, armar())
    assert len(ficha["criterios"]) == 5
    assert len(ficha["hitos"]) == 3
    assert [c["id"] for c in ficha["criterios"]] == ["CA-01", "CA-02", "CA-03", "CA-04", "CA-05"]
    assert [c["cubre"] for c in ficha["criterios"]] == [["RF-01"], ["RF-02"], ["RF-03"], ["RNF-01"], ["RNF-02"]]
    assert ficha["hitos"] == [
        {"id": "H1", "horas": 4.5, "cubre": ["RF-01"], "criterios": ["CA-01"]},
        {"id": "H2", "horas": 4.5, "cubre": ["RF-02", "RF-03"], "criterios": ["CA-02", "CA-03"]},
        {"id": "H3", "horas": 5.0, "cubre": ["RNF-01", "RNF-02"], "criterios": ["CA-04", "CA-05"]},
    ]
    assert (ficha["disponibles"], ficha["margen"]) == (20.0, 4.0)


def test_cargar_sin_secciones_4_y_5_devuelve_listas_vacias(tmp_path):
    texto = armar().split("## 4.")[0]
    ficha = cargar_texto(tmp_path, texto)
    assert (ficha["criterios"], ficha["hitos"], ficha["disponibles"], ficha["margen"]) == ([], [], None, None)


# 3. Defectos de la clase

def test_cli_defectos_de_la_clase_dan_los_cuatro_errores_en_orden(repo):
    escribir(repo, armar(CRITERIOS_CLASE, PLAN_CLASE))
    r = correr(repo)
    assert r.returncode == 1
    assert r.stdout.split("\n") == [
        "ERROR: RF-03 no tiene criterio de aceptacion",
        "ERROR: los hitos suman 18.0 h y el tope es 16.0 h",
        "ERROR: H4 no tiene criterio de aceptacion",
        "ERROR: CA-06 no lo comprueba ningun hito",
        "",
        "4 problema(s) por resolver",
        "",
    ]


def test_resumen_de_la_ficha_con_defectos(repo):
    escribir(repo, armar(CRITERIOS_CLASE, PLAN_CLASE))
    r = correr(repo, "resumen_ficha.py")
    assert r.returncode == 0
    lineas = r.stdout.split("\n")
    assert "Imprescindibles y RNF sin criterio: RF-03" in lineas
    assert "Horas planificadas: 18.0 h de 16.0 h posibles" in r.stdout
    assert "Criterios que ningun hito comprueba: CA-06" in lineas
    assert "Hitos sin criterio: H4" in lineas


# 4. Secciones pendientes

def test_cli_secciones_pendientes(repo):
    escribir(repo, armar(PENDIENTE, PENDIENTE))
    r = correr(repo)
    assert r.returncode == 1
    assert r.stdout.split("\n") == [
        "ERROR: la seccion 4 todavia tiene marcas",
        "ERROR: la seccion 5 todavia tiene marcas",
        "",
        "2 problema(s) por resolver",
        "",
    ]


# 5. Falta la revision

def test_cli_sin_revision(repo):
    (repo / "docs" / "revision_alcance.md").unlink()
    escribir(repo, armar())
    r = correr(repo)
    assert r.returncode == 1
    assert "ERROR: falta docs/revision_alcance.md: registra la revision cruzada" in r.stdout.split("\n")
    assert "1 problema(s) por resolver" in r.stdout


# 6. Revision cruzada

def revision(tmp_path, texto):
    ruta = tmp_path / "revision.md"
    ruta.write_text(texto, encoding="utf-8")
    return vfc.verificar_revision(str(ruta))


def test_revision_valida_con_y_sin_parentesis(tmp_path):
    assert revision(tmp_path, REVISION) == []
    sin = "- Hallazgo 1: uno\n  Decisión: aceptado.\n- Hallazgo 2: dos\n  Decisión: aceptado.\n"
    con = "- Hallazgo 1 (criterio 4): uno\n  Decisión: aceptado.\n- Hallazgo 2 (criterio 1): dos\n  Decisión: aceptado.\n"
    assert revision(tmp_path, sin) == []
    assert revision(tmp_path, con) == []


def test_revision_con_un_solo_hallazgo(tmp_path):
    assert revision(tmp_path, "- Hallazgo 1: uno\n  Decisión: aceptado.\n") == ["hay 1 hallazgos y se piden 2"]


@pytest.mark.parametrize("decision", ["aceptado", "rechazado", "aplazado"])
def test_revision_decisiones_validas(tmp_path, decision):
    texto = REVISION.replace("Decisión: rechazado.", f"Decisión: {decision}.")
    assert revision(tmp_path, texto) == []


@pytest.mark.parametrize("linea", [
    " Decisión: rechazado.",
    "    Decisión: rechazado.",
    "\tDecisión: rechazado.",
    "  Decision: rechazado.",
    "  Decisión: Aceptado.",
])
def test_revision_decision_mal_escrita(tmp_path, linea):
    texto = REVISION.replace("  Decisión: rechazado.", linea)
    assert revision(tmp_path, texto) == ["cada hallazgo necesita su linea 'Decisión:'"]


# 7. Aviso de criterio sin dato concreto

def test_cli_criterio_sin_dato_es_aviso_y_sale_0(repo):
    escribir(repo, armar(CRITERIOS.replace('Al enviar "hola" la respuesta es un JSON.', "La respuesta es un JSON.")))
    r = correr(repo)
    assert r.returncode == 0
    assert r.stdout.split("\n") == [
        "AVISO: CA-01 no tiene ningun dato concreto",
        "Ficha verificada: las cinco secciones son coherentes",
        "",
    ]


# 8. Errores de formato y de coherencia

def test_horas_exactamente_en_el_tope_no_son_error(tmp_path):
    # tope = 20 - 4 = 16 h; H1 4.5 + H2 4,5 + H3 7 = 16.0
    errores = errores_de(tmp_path, plan=PLAN.replace("H3 (5 h)", "H3 (7 h)"))
    assert not any("los hitos suman" in e for e in errores)


def test_horas_sobre_el_tope_por_media_hora_son_error(tmp_path):
    errores = errores_de(tmp_path, plan=PLAN.replace("H3 (5 h)", "H3 (7.5 h)"))
    assert "los hitos suman 16.5 h y el tope es 16.0 h" in errores


def test_hito_con_horas_en_vez_de_h(tmp_path):
    errores = errores_de(tmp_path, plan=PLAN.replace("H3 (5 h)", "H3 (3 horas)"))
    assert any(e.startswith("1 hito(s) no siguen el formato") for e in errores)


def test_criterio_sin_parentesis(tmp_path):
    errores = errores_de(tmp_path, criterios=CRITERIOS.replace("- CA-02 (RF-02):", "- CA-02:"))
    assert any(e.startswith("1 criterio(s) no siguen el formato") for e in errores)


def test_faltan_horas_disponibles_y_margen(tmp_path):
    plan = PLAN.replace("Horas disponibles: 20 h\nMargen de imprevistos: 4 h\n", "")
    assert errores_de(tmp_path, plan=plan) == [
        "faltan las lineas 'Horas disponibles:' y 'Margen de imprevistos:'"]


def test_menos_de_tres_hitos(tmp_path):
    plan = PLAN.replace("Cubre: RF-01.", "Cubre: RF-01, RNF-01, RNF-02.").replace(
        "Se comprueba con: CA-01.", "Se comprueba con: CA-01, CA-04, CA-05.").rsplit("\n", 1)[0]
    assert errores_de(tmp_path, plan=plan) == ["hay 2 hitos y se piden entre 3 y 6"]


def test_mas_de_seis_hitos(tmp_path):
    extra = "".join(f"\n- H{n} (0 h): Extra. Cubre: RF-01. Se comprueba con: CA-01." for n in range(4, 8))
    assert errores_de(tmp_path, plan=PLAN + extra) == ["hay 7 hitos y se piden entre 3 y 6"]


def test_criterio_cubre_rf_inexistente(tmp_path):
    criterios = CRITERIOS + '\n- CA-06 (RF-09): Responde "x".'
    plan = PLAN.replace("Se comprueba con: CA-01.", "Se comprueba con: CA-01, CA-06.")
    assert errores_de(tmp_path, criterios, plan) == ["CA-06 cubre RF-09, que no existe"]


def test_hito_usa_criterio_inexistente(tmp_path):
    plan = PLAN.replace("Se comprueba con: CA-01.", "Se comprueba con: CA-01, CA-99.")
    assert errores_de(tmp_path, plan=plan) == ["H1 usa CA-99, que no existe"]


def test_imprescindible_sin_hito(tmp_path):
    plan = PLAN.replace("Cubre: RF-02, RF-03.", "Cubre: RF-02.")
    assert errores_de(tmp_path, plan=plan) == ["RF-03 imprescindible sin hito que lo cubra"]


# 9. Sin ficha

@pytest.mark.parametrize("script", ["resumen_ficha.py", "verificar_ficha_completa.py"])
def test_cli_sin_ficha_sale_con_mensaje(tmp_path, script):
    for nombre in SCRIPTS:
        shutil.copy(RAIZ / nombre, tmp_path / nombre)
    r = correr(tmp_path, script)
    assert r.returncode != 0
    assert "No existe docs/ficha_diseno_funcional.md" in r.stderr


# Ficha real del repositorio (secciones 4 y 5 del Bloque 34)

@pytest.fixture
def ficha_real():
    return ficha_datos.cargar(RAIZ / ficha_datos.RUTA)


def test_ficha_real_cuenta_criterios_hitos_y_horas(ficha_real):
    assert len(ficha_real["criterios"]) == 11
    assert len(ficha_real["hitos"]) == 5
    assert sum(h["horas"] for h in ficha_real["hitos"]) == 23.5
    assert ficha_real["disponibles"] - ficha_real["margen"] == 24.0


def test_ficha_real_cobertura_completa(ficha_real):
    con_criterio = {r for c in ficha_real["criterios"] for r in c["cubre"]}
    exigidos = ficha_real["cajones"]["Imprescindible"] + list(ficha_real["rnf"])
    assert [r for r in exigidos if r not in con_criterio] == []
    probados = {c for h in ficha_real["hitos"] for c in h["criterios"]}
    assert {c["id"] for c in ficha_real["criterios"]} - probados == set()
    assert [h["id"] for h in ficha_real["hitos"] if not h["criterios"]] == []


def test_ficha_real_sin_pendientes_y_sin_errores(ficha_real):
    assert "[PENDIENTE" not in ficha_real["texto4"]
    assert "[PENDIENTE" not in ficha_real["texto5"]
    assert vfc.verificar_pendientes(ficha_real) == []
    assert vfc.verificar_criterios(ficha_real) == ([], [])
    assert vfc.verificar_plan(ficha_real) == []


def test_ficha_real_criterios_futuros(ficha_real):
    textos = {c["id"]: c["texto"] for c in ficha_real["criterios"]}
    assert "Criterio futuro" in textos["CA-10"]
    assert "Criterio futuro" in textos["CA-11"]


def test_cli_ficha_real_solo_falla_por_la_revision(tmp_path):
    """La revision cruzada aun no existe: es el unico error esperado."""
    for script in SCRIPTS:
        shutil.copy(RAIZ / script, tmp_path / script)
    (tmp_path / "docs").mkdir()
    for nombre in ("ficha_diseno_funcional.md", "diagrama_arquitectura_servicio.png"):
        shutil.copy(RAIZ / "docs" / nombre, tmp_path / "docs" / nombre)
    r = correr(tmp_path)
    assert r.returncode == 1
    assert r.stdout.split("\n") == [
        "ERROR: falta docs/revision_alcance.md: registra la revision cruzada",
        "",
        "1 problema(s) por resolver",
        "",
    ]


# 10. Sin tabuladores

@pytest.mark.parametrize("script", ["ficha_datos.py", "resumen_ficha.py", "verificar_ficha_completa.py"])
def test_scripts_sin_tabuladores(script):
    assert "\t" not in (RAIZ / script).read_text(encoding="utf-8")
