import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent

_spec = importlib.util.spec_from_file_location("verificar_ficha_raiz", RAIZ / "verificar_ficha.py")
vf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vf)

PROBLEMA = ("Un equipo de TI de una empresa pequeña revisa a mano unas 15 fichas al mes (estimación), "
            "cerca de 30 minutos cada una. Se espera una explicación con su fuente en menos de 2 minutos.")

REQ = """### Requerimientos funcionales
- RF-01: El usuario envía una pregunta y recibe una respuesta en JSON.
- RF-02: Cada respuesta incluye al menos una fuente citada.
- RF-03: El servicio descarta fragmentos con instrucciones inyectadas.
- RF-04: El servicio cruza un CVE con un inventario simulado.
### Requerimientos no funcionales
- RNF-01: El endpoint responde en menos de 10 segundos en 9 de 10 consultas de prueba.
- RNF-02: Ninguna de las 10 consultas de prueba deja la pregunta completa en los registros.
### Alcance
Imprescindible: RF-01, RF-02
Deseable: RF-03
Fuera de alcance: RF-04 (requiere sistemas reales)"""

ARQ = """Diagrama: docs/diagrama.png
- Modelo: Claude mediante API."""


def armar(problema=PROBLEMA, req=REQ, arq=ARQ, extra=""):
    return (f"# Ficha de Diseño Funcional\n\n## 1. Problema de negocio\n{problema}\n\n"
            f"## 2. Requerimientos y alcance (MVP)\n{req}\n\n## 3. Arquitectura de la solución\n{arq}\n\n"
            f"## 4. Criterios de aceptación\n[PENDIENTE: se completa en el Bloque 34]\n\n"
            f"## 5. Plan de construcción por hitos\n[PENDIENTE: se completa en el Bloque 34]\n{extra}")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """Carpeta de trabajo con docs/diagrama.png presente y como directorio actual."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "diagrama.png").write_bytes(b"png")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_ficha_completa_no_da_errores_ni_avisos(repo):
    assert vf.verificar(armar()) == ([], [])


def test_secciones_4_y_5_pendientes_no_son_error(repo):
    errores, _ = vf.verificar(armar())
    assert errores == []


def test_texto_sin_secciones_reporta_las_cinco(repo):
    errores, avisos = vf.verificar("sin nada\n")
    assert errores == [f"falta la seccion {n} ({c})" for n, c in vf.SECCIONES.items()]
    assert avisos == []


def test_seccion_con_nombre_cambiado_se_reporta(repo):
    texto = armar().replace("## 3. Arquitectura de la solución", "## 3. Diseño técnico")
    assert vf.verificar(texto)[0] == ["falta la seccion 3 (arquitectura)"]


def test_marcas_completar_en_secciones_1_a_3(repo):
    texto = armar(problema="[COMPLETAR: algo]", arq="[COMPLETAR: algo]")
    assert vf.verificar(texto)[0] == [
        "la seccion 1 todavia tiene marcas [COMPLETAR]",
        "la seccion 3 todavia tiene marcas [COMPLETAR]",
    ]


def test_palabra_de_solucion_en_el_problema_es_solo_aviso(repo):
    errores, avisos = vf.verificar(armar(problema="Se necesita un chatbot para soporte."))
    assert errores == []
    assert avisos == ["el problema menciona la solucion ('chatbot')"]


def test_rag_como_palabra_suelta_avisa_pero_fragmento_no(repo):
    assert vf.verificar(armar(problema="Un fragmento largo y un RAG."))[1] == [
        "el problema menciona la solucion ('rag')"]
    assert vf.verificar(armar(problema="Un fragmento largo del manual."))[1] == []


def test_aviso_ignora_tildes_y_mayusculas(repo):
    avisos = vf.verificar(armar(problema="Usa Inteligencia Artificial."))[1]
    assert avisos == ["el problema menciona la solucion ('inteligencia artificial')"]


def test_menos_de_tres_rf_y_dos_rnf(repo):
    req = ("- RF-01: uno\n- RF-02: dos\n- RNF-01: con 5 segundos\n"
           "Imprescindible: RF-01\nDeseable: RF-02\nFuera de alcance: ninguno")
    errores = vf.verificar(armar(req=req))[0]
    assert "hay 2 RF y se piden al menos 3" in errores
    assert "hay 1 RNF y se piden al menos 2" in errores


def test_rnf_sin_numero_se_rechaza(repo):
    req = REQ.replace("en menos de 10 segundos en 9 de 10 consultas de prueba", "rápido")
    assert vf.verificar(armar(req=req))[0] == ["RNF-01 no tiene ningun numero: no se puede comprobar"]


def test_formato_rf_con_asterisco_no_cuenta(repo):
    req = REQ.replace("- RF-03:", "* RF-03:")
    assert vf.verificar(armar(req=req))[0] == ["RF-03 aparece en el alcance pero no esta definido"]


def test_seis_imprescindibles_exceden_el_maximo(repo):
    filas = "\n".join(f"- RF-{n:02d}: requerimiento {n}" for n in range(1, 7))
    req = (f"{filas}\n- RNF-01: 10 segundos\n- RNF-02: 5 consultas\n"
           "Imprescindible: RF-01, RF-02, RF-03, RF-04, RF-05, RF-06\nDeseable: ninguno\nFuera de alcance: ninguno")
    assert vf.verificar(armar(req=req))[0] == ["el MVP tiene 6 imprescindibles (maximo orientativo: 5)"]


def test_cinco_imprescindibles_es_el_limite_aceptado(repo):
    filas = "\n".join(f"- RF-{n:02d}: requerimiento {n}" for n in range(1, 6))
    req = (f"{filas}\n- RNF-01: 10 segundos\n- RNF-02: 5 consultas\n"
           "Imprescindible: RF-01, RF-02, RF-03, RF-04, RF-05\nDeseable: ninguno\nFuera de alcance: ninguno")
    assert vf.verificar(armar(req=req))[0] == []


def test_rf_en_dos_cajones_y_rf_en_ninguno(repo):
    req = REQ.replace("Deseable: RF-03", "Deseable: RF-03, RF-01").replace(
        "Fuera de alcance: RF-04 (requiere sistemas reales)", "Fuera de alcance: ninguno")
    errores = vf.verificar(armar(req=req))[0]
    assert "RF-01 debe estar en exactamente un cajon (esta en 2)" in errores
    assert "RF-04 debe estar en exactamente un cajon (esta en 0)" in errores


def test_rf_clasificado_pero_no_definido(repo):
    req = REQ.replace("Imprescindible: RF-01, RF-02", "Imprescindible: RF-01, RF-02, RF-09")
    assert "RF-09 aparece en el alcance pero no esta definido" in vf.verificar(armar(req=req))[0]


def test_falta_una_linea_de_cajon(repo):
    req = REQ.replace("Deseable: RF-03\n", "")
    errores = vf.verificar(armar(req=req))[0]
    assert "falta la linea 'Deseable:' en el alcance" in errores


def test_sin_imprescindibles(repo):
    req = REQ.replace("Imprescindible: RF-01, RF-02", "Imprescindible: ninguno").replace(
        "Deseable: RF-03", "Deseable: RF-01, RF-02, RF-03")
    assert "el MVP no tiene ningun RF imprescindible" in vf.verificar(armar(req=req))[0]


def test_limite_conocido_una_linea_de_cajon_vacia_toma_los_RF_de_la_linea_siguiente():
    """El patron de la clase usa \\s* tras los dos puntos: con la linea vacia captura la linea de abajo. Se escribe 'ninguno'."""
    req = REQ.replace("Deseable: RF-03", "Deseable:")
    errores = vf.verificar(armar(req=req))[0]
    assert "RF-04 debe estar en exactamente un cajon (esta en 2)" in errores


def test_seccion_3_sin_referencia_a_diagrama(repo):
    assert vf.verificar(armar(arq="- Modelo: Claude."))[0] == ["la seccion 3 no referencia ningun diagrama en docs/"]


def test_diagrama_referenciado_que_no_existe(repo):
    (repo / "docs" / "diagrama.png").unlink()
    assert vf.verificar(armar())[0] == ["el diagrama docs/diagrama.png no existe en el repositorio"]


def test_limite_conocido_un_png_vacio_pasa(repo):
    """El verificador solo comprueba que el archivo exista, no que sea una imagen valida."""
    (repo / "docs" / "diagrama.png").write_bytes(b"")
    assert vf.verificar(armar())[0] == []


def test_importar_el_modulo_no_ejecuta_nada(capsys):
    spec = importlib.util.spec_from_file_location("vf_otra_vez", RAIZ / "verificar_ficha.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    assert capsys.readouterr().out == ""


def _correr(cwd, script="verificar_ficha.py"):
    shutil.copy(RAIZ / script, cwd / script)
    return subprocess.run([sys.executable, script], cwd=cwd, capture_output=True, text=True, timeout=60)


def test_cli_sin_ficha_sale_con_mensaje(tmp_path):
    r = _correr(tmp_path)
    assert r.returncode != 0
    assert "No existe docs/ficha_diseno_funcional.md" in r.stderr


def test_cli_ficha_valida_sale_0(repo):
    (repo / "docs" / "ficha_diseno_funcional.md").write_text(armar(), encoding="utf-8")
    r = _correr(repo)
    assert (r.returncode, r.stdout.strip()) == (0, "Ficha verificada: secciones 1 a 3 completas")


def test_cli_con_errores_sale_1_y_cuenta_los_problemas(repo):
    (repo / "docs" / "ficha_diseno_funcional.md").write_text(armar(arq="- Modelo: Claude."), encoding="utf-8")
    r = _correr(repo)
    assert r.returncode == 1
    assert "ERROR: la seccion 3 no referencia ningun diagrama en docs/" in r.stdout
    assert "1 problema(s) por resolver" in r.stdout


def test_cli_sobre_el_esqueleto_da_exactamente_los_tres_errores_de_la_clase(tmp_path):
    shutil.copy(RAIZ / "crear_ficha.py", tmp_path / "crear_ficha.py")
    subprocess.run([sys.executable, "crear_ficha.py"], cwd=tmp_path, capture_output=True, text=True, timeout=60, check=True)
    r = _correr(tmp_path)
    assert r.returncode == 1
    assert r.stdout.split("\n") == [
        "ERROR: la seccion 1 todavia tiene marcas [COMPLETAR]",
        "ERROR: la seccion 2 todavia tiene marcas [COMPLETAR]",
        "ERROR: la seccion 3 todavia tiene marcas [COMPLETAR]",
        "",
        "3 problema(s) por resolver",
        "",
    ]


def test_la_ficha_real_del_repositorio_pasa_el_verificador(monkeypatch):
    monkeypatch.chdir(RAIZ)
    texto = (RAIZ / vf.RUTA).read_text(encoding="utf-8")
    assert vf.verificar(texto) == ([], [])


def test_la_ficha_real_no_nombra_la_solucion_en_el_problema(monkeypatch):
    monkeypatch.chdir(RAIZ)
    secciones = vf.leer_secciones((RAIZ / vf.RUTA).read_text(encoding="utf-8"))
    assert secciones[1][1] and "[COMPLETAR" not in secciones[1][1]
    assert "estimación" in secciones[1][1]


def test_los_nombres_de_la_seccion_3_estan_en_la_fuente_del_diagrama():
    """Regla clave de la clase: el nombre de cada componente es igual en el texto y en las cajas."""
    ficha = (RAIZ / vf.RUTA).read_text(encoding="utf-8")
    fuente = (RAIZ / "docs" / "diagrama_arquitectura_servicio.dot").read_text(encoding="utf-8")
    for nombre in ("Claude Sonnet 5.5", "Chroma", "Gemini", "Orquestación", "FastAPI", "Docker"):
        assert nombre in ficha and nombre in fuente
