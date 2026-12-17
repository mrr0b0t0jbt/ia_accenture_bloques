import subprocess
from types import SimpleNamespace

import pytest

import verificar_readme as v

BT = chr(96)
VALLA = BT * 3

README_BUENO = "\n".join([
    "# Proyecto",
    "",
    "Linea uno de la descripcion.",
    "Linea dos de la descripcion.",
    "Linea tres de la descripcion.",
    "",
    "## Requisitos",
    "",
    "Los puertos 8000 y 8081 libres. Python 3.12 o superior.",
    "",
    "## Instalación para desarrollo",
    "",
    VALLA + "bash",
    "python -m venv .venv",
    "pip install -r requirements.txt",
    VALLA,
    "",
    "## Configuración",
    "",
    VALLA + "bash",
    "cp .env.example .env             # Linux",
    "# copy .env.example .env         # Windows",
    VALLA,
    "",
    "| Variable | Uso |",
    "|---|---|",
    "| " + BT + "CLAVE_API_KEY" + BT + " | (secreto) la clave |",
    "| " + BT + "ENTORNO" + BT + " | (configuración) desarrollo o produccion |",
    "",
    "## Cómo arrancar",
    "",
    VALLA + "bash",
    "python -m uvicorn servicio.main:app --port 8000",
    VALLA,
    "",
    "API: http://127.0.0.1:8000/docs. Interfaz: http://127.0.0.1:8081",
    "",
    "## Cómo comprobar que funciona",
    "",
    "Pide " + BT + "http://127.0.0.1:8000/salud" + BT + ".",
    "",
    "## Pruebas",
    "",
    VALLA + "bash",
    "python -m pytest -q",
    VALLA,
    "",
    "## Decisiones técnicas",
    "",
    "- Una decision.",
    "",
    "## Limitaciones conocidas",
    "",
    "- Una limitacion.",
    "",
    "## Estructura del repositorio",
    "",
    "- " + BT + "servicio/" + BT + ": la API.",
    "",
    "## Problemas frecuentes",
    "",
    "- Un problema.",
    "",
])

CONFIG = "\n".join([
    "import os",
    "",
    "def _valor(nombre):",
    "    return os.environ.get(nombre)",
    "",
    "def entorno():",
    "    return _valor(\"ENTORNO\") or \"desarrollo\"",
    "",
    "def clave():",
    "    return _valor(\"CLAVE_API_KEY\")",
    "",
])

COMPOSE = "\n".join([
    "services:",
    "  api:",
    "    ports:",
    "      - \"127.0.0.1:8000:8000\"",
    "  interfaz:",
    "    ports:",
    "      - \"127.0.0.1:8081:8000\"",
    "",
])


@pytest.fixture
def proyecto(tmp_path):
    (tmp_path / "servicio").mkdir()
    (tmp_path / "servicio" / "config.py").write_text(CONFIG, encoding="utf-8")
    (tmp_path / "servicio" / "main.py").write_text("app = None\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("CLAVE_API_KEY=\nENTORNO=\n", encoding="utf-8")
    (tmp_path / "compose.yaml").write_text(COMPOSE, encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM python:3.12-slim\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("pytest\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(README_BUENO, encoding="utf-8")
    return tmp_path


def sin(texto, bloque):
    assert bloque in texto
    return texto.replace(bloque, "")


# --- README-1: secciones -------------------------------------------------

def test_secciones_completas_pasan():
    ok, evidencia = v.secciones_presentes(README_BUENO)
    assert ok
    assert "10 secciones" in evidencia


def test_secciones_dice_cuales_faltan():
    texto = sin(README_BUENO, "## Decisiones técnicas\n")
    ok, evidencia = v.secciones_presentes(texto)
    assert not ok
    assert "Decisiones" in evidencia


def test_secciones_nombra_todas_las_que_faltan():
    ok, evidencia = v.secciones_presentes("# P\n\n## Requisitos\nx\n")
    assert not ok
    for nombre in ("Instalación", "Decisiones", "Limitaciones", "Estructura"):
        assert nombre in evidencia


def test_el_titulo_se_reconoce_sin_tildes_ni_mayusculas():
    texto = README_BUENO.replace("## Decisiones técnicas", "## DECISIONES TECNICAS")
    assert v.secciones_presentes(texto)[0]


# --- README-2: variables -------------------------------------------------

def test_variables_documentadas_pasan_aunque_la_seccion_tenga_un_comentario_de_shell(proyecto):
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert ok, evidencia
    assert "2 variables" in evidencia


def test_variables_una_declarada_sin_documentar_se_nombra(proyecto):
    (proyecto / ".env.example").write_text("CLAVE_API_KEY=\nENTORNO=\nREGION=\n", encoding="utf-8")
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert not ok
    assert "REGION no esta documentada en el README" in evidencia


def test_variables_una_leida_en_el_codigo_y_no_declarada_se_nombra(proyecto):
    codigo = CONFIG + "\ndef region():\n    return _valor(\"REGION\")\n"
    (proyecto / "servicio" / "config.py").write_text(codigo, encoding="utf-8")
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert not ok
    assert "REGION se lee en el codigo y no esta en .env.example" in evidencia


def test_variables_reconoce_environ_get_con_literal(proyecto):
    codigo = CONFIG + "\nPUERTO = os.environ.get(\"PUERTO\")\n"
    (proyecto / "servicio" / "config.py").write_text(codigo, encoding="utf-8")
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert not ok
    assert "PUERTO se lee en el codigo" in evidencia


def test_variables_reconoce_los_ayudantes_estado_y_exigir(proyecto):
    codigo = CONFIG + "\ndef a():\n    return _estado(\"AAA_X\")\n\ndef b():\n    return _exigir(\"BBB_X\")\n"
    (proyecto / "servicio" / "config.py").write_text(codigo, encoding="utf-8")
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert not ok
    assert "AAA_X se lee" in evidencia
    assert "BBB_X se lee" in evidencia


def test_variables_reconoce_getenv_y_environ_con_corchetes(proyecto):
    codigo = CONFIG + "\nA = os.getenv(\"AAA_X\")\nB = os.environ[\"BBB_X\"]\n"
    (proyecto / "servicio" / "config.py").write_text(codigo, encoding="utf-8")
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert not ok
    assert "AAA_X se lee" in evidencia
    assert "BBB_X se lee" in evidencia


def test_variables_una_documentada_que_no_existe_se_nombra(proyecto):
    texto = README_BUENO.replace(
        "| " + BT + "ENTORNO" + BT + " |",
        "| " + BT + "FANTASMA" + BT + " | (secreto) x |\n| " + BT + "ENTORNO" + BT + " |",
    )
    ok, evidencia = v.variables(texto, proyecto)
    assert not ok
    assert "FANTASMA esta en el README y no existe" in evidencia


def test_variables_sin_decir_si_es_secreto_o_dato_falla(proyecto):
    texto = README_BUENO.replace("(secreto) la clave", "la clave")
    ok, evidencia = v.variables(texto, proyecto)
    assert not ok
    assert "CLAVE_API_KEY no dice si es secreto o dato" in evidencia


def test_variables_sin_ninguna_lectura_en_el_codigo_no_pasa_en_vacio(proyecto):
    (proyecto / "servicio" / "config.py").write_text("X = 1\n", encoding="utf-8")
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert not ok
    assert "ninguna lectura" in evidencia


def test_variables_sin_ninguna_declarada_no_pasa_en_vacio(proyecto):
    (proyecto / ".env.example").write_text("# solo comentarios\n", encoding="utf-8")
    ok, evidencia = v.variables(README_BUENO, proyecto)
    assert not ok
    assert "no declara ninguna variable" in evidencia


# --- README-3: comandos ---------------------------------------------------

def test_comandos_validos_pasan_y_se_cuentan(proyecto):
    ok, evidencia = v.comandos_validos(README_BUENO, proyecto)
    assert ok, evidencia
    assert evidencia.startswith("5 comandos")


def test_comando_a_archivo_inexistente_falla(proyecto):
    ok, evidencia = v.comandos_validos(VALLA + "\npython no_existe.py\n" + VALLA, proyecto)
    assert not ok
    assert "no existe no_existe.py" in evidencia


def test_comando_con_modulo_desconocido_falla(proyecto):
    ok, evidencia = v.comandos_validos(VALLA + "\npython -m rarisimo\n" + VALLA, proyecto)
    assert not ok
    assert "modulo desconocido: python -m rarisimo" in evidencia


def test_cp_de_un_archivo_inexistente_falla(proyecto):
    ok, evidencia = v.comandos_validos(VALLA + "\ncp .env.nada .env\n" + VALLA, proyecto)
    assert not ok
    assert "no existe .env.nada" in evidencia


def test_pip_con_un_archivo_inexistente_falla(proyecto):
    ok, evidencia = v.comandos_validos(VALLA + "\npip install -r nada.txt\n" + VALLA, proyecto)
    assert not ok
    assert "no existe nada.txt" in evidencia


def test_comandos_acepta_un_interprete_con_ruta(proyecto):
    ok, evidencia = v.comandos_validos(VALLA + "\n.venv/bin/python -m pytest -v\n" + VALLA, proyecto)
    assert ok, evidencia
    ok, evidencia = v.comandos_validos(VALLA + "\n.venv/bin/python no_existe.py\n" + VALLA, proyecto)
    assert not ok


def test_comandos_en_linea_tambien_se_comprueban(proyecto):
    ok, evidencia = v.comandos_validos("Ejecuta " + BT + "python no_existe.py" + BT + ".", proyecto)
    assert not ok
    assert "no_existe.py" in evidencia


def test_un_readme_sin_comandos_no_pasa_en_vacio(proyecto):
    ok, evidencia = v.comandos_validos("Sin nada que ejecutar.", proyecto)
    assert not ok
    assert "ningun comando" in evidencia


def test_un_comentario_al_final_de_un_comando_no_lo_oculta(proyecto):
    ok, evidencia = v.comandos_validos(VALLA + "\ncp .env.nada .env   # Linux\n" + VALLA, proyecto)
    assert not ok
    assert "no existe .env.nada" in evidencia


def test_los_comentarios_de_un_bloque_no_cuentan_como_comandos(proyecto):
    ok, _ = v.comandos_validos(VALLA + "\n# python no_existe.py\n" + VALLA, proyecto)
    assert not ok


# --- README-4: rutas -------------------------------------------------------

def test_rutas_existentes_pasan(proyecto):
    ok, evidencia = v.rutas_validas(README_BUENO, proyecto)
    assert ok, evidencia


def test_ruta_inexistente_se_nombra(proyecto):
    ok, evidencia = v.rutas_validas("Mira " + BT + "docs/no_existe.md" + BT + ".", proyecto)
    assert not ok
    assert "docs/no_existe.md" in evidencia


def test_un_readme_sin_rutas_no_pasa_en_vacio(proyecto):
    ok, evidencia = v.rutas_validas("Sin nada que citar.", proyecto)
    assert not ok
    assert "ningun archivo" in evidencia


def test_una_etiqueta_de_imagen_no_es_una_ruta(proyecto):
    texto = "Usa " + BT + "servicio/" + BT + " y la imagen " + BT + "empresa/api:0.3" + BT + "."
    ok, evidencia = v.rutas_validas(texto, proyecto)
    assert ok, evidencia


def test_el_indice_y_el_entorno_virtual_no_se_exigen(proyecto):
    texto = "Usa " + BT + "servicio/" + BT + ", " + BT + "vectorstore/" + BT + " y " + BT + ".venv/bin/python" + BT + "."
    ok, evidencia = v.rutas_validas(texto, proyecto)
    assert ok, evidencia


def test_una_carpeta_con_barra_final_se_busca_sin_ella(proyecto):
    ok, _ = v.rutas_validas("Mira " + BT + "servicio/" + BT + ".", proyecto)
    assert ok
    ok, _ = v.rutas_validas("Mira " + BT + "otra/" + BT + ".", proyecto)
    assert not ok


def test_una_ruta_que_empieza_con_http_pero_no_es_direccion_se_comprueba(proyecto):
    ok, evidencia = v.rutas_validas(BT + "servicio/main.py" + BT + " " + BT + "http_cliente/x.py" + BT, proyecto)
    assert not ok
    assert "no existe http_cliente/x.py" in evidencia


def test_las_rutas_absolutas_las_direcciones_y_los_patrones_se_ignoran(proyecto):
    texto = " ".join(
        BT + x + BT for x in ("/salud", "http://x/y", "a/{b}", "a/*.py", "a/<b>", "A=b/c")
    ) + " y " + BT + "servicio/main.py" + BT
    ok, evidencia = v.rutas_validas(texto, proyecto)
    assert ok, evidencia


# --- README-5: puertos -------------------------------------------------------

def test_puertos_coinciden_con_el_formato_de_direccion_y_puerto(proyecto):
    ok, evidencia = v.puertos(README_BUENO, proyecto)
    assert ok, evidencia
    assert evidencia == "puertos del README: 8000, 8081"


def test_puertos_acepta_el_formato_sin_direccion(proyecto):
    (proyecto / "compose.yaml").write_text(
        "ports:\n  - \"8000:8000\"\n  - \"8081:8000\"\n", encoding="utf-8"
    )
    ok, evidencia = v.puertos(README_BUENO, proyecto)
    assert ok, evidencia


def test_un_puerto_de_compose_que_el_readme_no_cita_se_nombra(proyecto):
    (proyecto / "compose.yaml").write_text(COMPOSE + "      - \"127.0.0.1:9090:80\"\n", encoding="utf-8")
    ok, evidencia = v.puertos(README_BUENO, proyecto)
    assert not ok
    assert "el puerto 9090 de compose.yaml no esta" in evidencia


def test_un_puerto_del_readme_que_compose_no_publica_se_nombra(proyecto):
    texto = README_BUENO + "\nOtra: http://127.0.0.1:7777\n"
    ok, evidencia = v.puertos(texto, proyecto)
    assert not ok
    assert "el README usa 7777 y compose.yaml no" in evidencia


def test_un_compose_sin_puertos_no_pasa_en_vacio(proyecto):
    (proyecto / "compose.yaml").write_text("services:\n  api:\n    image: x\n", encoding="utf-8")
    ok, evidencia = v.puertos(README_BUENO, proyecto)
    assert not ok
    assert "no publica ningun puerto" in evidencia


# --- README-6: secretos --------------------------------------------------------

def test_un_readme_sin_secretos_pasa():
    ok, evidencia = v.sin_secretos(README_BUENO)
    assert ok
    assert evidencia == "ninguna clave ni valor de secreto"


def test_un_secreto_asignado_en_el_readme_se_detecta_por_linea():
    texto = "Linea uno\nCLAUDE_API_KEY=" + "valor" * 3 + "\n"
    ok, evidencia = v.sin_secretos(texto)
    assert not ok
    assert "linea 2: valor de secreto" in evidencia
    assert "valor" * 3 not in evidencia


def test_una_clave_de_google_con_su_forma_se_detecta_sin_mostrarla():
    clave = "AIza" + "x" * 35
    ok, evidencia = v.sin_secretos("Usa " + clave + " para probar")
    assert not ok
    assert "linea 1: clave" in evidencia
    assert clave not in evidencia


def test_una_clave_de_anthropic_con_su_forma_se_detecta_sin_mostrarla():
    clave = "sk-ant-" + "y" * 24
    ok, evidencia = v.sin_secretos("Usa " + clave + " para probar")
    assert not ok
    assert "linea 1: clave" in evidencia
    assert clave not in evidencia


def test_nombrar_el_secreto_sin_valor_no_es_un_hallazgo():
    ok, _ = v.sin_secretos("CLAUDE_API_KEY=\nENTORNO=")
    assert ok


# --- README-7: version de Python -------------------------------------------------

def test_la_version_del_readme_y_la_de_la_imagen_coinciden(proyecto):
    ok, evidencia = v.version_de_python(README_BUENO, proyecto)
    assert ok
    assert evidencia == "el README y la imagen coinciden: Python 3.12"


def test_una_version_distinta_de_la_imagen_falla_y_dice_ambas(proyecto):
    (proyecto / "Dockerfile").write_text("FROM python:3.13-slim\n", encoding="utf-8")
    ok, evidencia = v.version_de_python(README_BUENO, proyecto)
    assert not ok
    assert evidencia == "la imagen usa 3.13; el README dice 3.12"


def test_un_readme_sin_version_dice_ninguna(proyecto):
    ok, evidencia = v.version_de_python("Sin version.", proyecto)
    assert not ok
    assert evidencia.endswith("el README dice ninguna")


def test_un_dockerfile_sin_imagen_de_python_falla_con_un_mensaje_claro(proyecto):
    (proyecto / "Dockerfile").write_text("FROM ubuntu:24.04\n", encoding="utf-8")
    ok, evidencia = v.version_de_python(README_BUENO, proyecto)
    assert not ok
    assert "no parte de una imagen python" in evidencia


# --- README-8: pruebas ---------------------------------------------------------------

def falso_subprocess(llamadas, codigo, salida):
    def run(orden, **kw):
        llamadas.append((orden, kw))
        return SimpleNamespace(returncode=codigo, stdout=salida)
    return SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired)


def test_pruebas_que_pasan_cumplen_y_se_lanzan_con_x_desde_la_raiz(monkeypatch, proyecto):
    llamadas = []
    monkeypatch.setattr(v, "subprocess", falso_subprocess(llamadas, 0, "3 passed in 0.1s\n"))
    ok, evidencia = v.pruebas_ejecutan(README_BUENO, proyecto)
    assert ok
    assert evidencia == "el comando de pruebas del README termina bien"
    orden, kw = llamadas[0]
    assert orden[1:] == ["-m", "pytest", "-q", "-x"]
    assert kw["cwd"] == proyecto
    assert kw["timeout"] == v.TOPE_PRUEBAS


def test_pruebas_que_fallan_no_cumplen_y_citan_la_ultima_linea(monkeypatch, proyecto):
    monkeypatch.setattr(v, "subprocess", falso_subprocess([], 1, "linea\n1 failed, 78 passed in 0.5s\n"))
    ok, evidencia = v.pruebas_ejecutan(README_BUENO, proyecto)
    assert not ok
    assert evidencia == "pytest termina con 1: 1 failed, 78 passed in 0.5s"


def test_pruebas_sin_salida_no_rompen_el_mensaje(monkeypatch, proyecto):
    monkeypatch.setattr(v, "subprocess", falso_subprocess([], 2, ""))
    ok, evidencia = v.pruebas_ejecutan(README_BUENO, proyecto)
    assert not ok
    assert evidencia == "pytest termina con 2: "


def test_un_readme_sin_comando_de_pruebas_no_ejecuta_nada(monkeypatch, proyecto):
    llamadas = []
    monkeypatch.setattr(v, "subprocess", falso_subprocess(llamadas, 0, "1 passed\n"))
    ok, evidencia = v.pruebas_ejecutan("Sin comando.", proyecto)
    assert not ok
    assert "no dice como ejecutar las pruebas" in evidencia
    assert llamadas == []


def test_el_comando_con_ruta_del_interprete_tambien_cuenta(monkeypatch, proyecto):
    monkeypatch.setattr(v, "subprocess", falso_subprocess([], 0, "1 passed\n"))
    ok, _ = v.pruebas_ejecutan(VALLA + "\n.venv/bin/python -m pytest -v\n" + VALLA, proyecto)
    assert ok


def test_pruebas_que_se_pasan_del_tiempo_fallan_con_el_tope(monkeypatch, proyecto):
    def run(orden, **kw):
        raise subprocess.TimeoutExpired(orden, kw["timeout"])
    monkeypatch.setattr(v, "subprocess", SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired))
    ok, evidencia = v.pruebas_ejecutan(README_BUENO, proyecto)
    assert not ok
    assert f"pytest tardo mas de {v.TOPE_PRUEBAS} s" == evidencia


# --- main ---------------------------------------------------------------------------------

def test_main_con_todo_en_orden_sale_con_0(monkeypatch, proyecto, capsys):
    monkeypatch.setattr(v, "pruebas_ejecutan", lambda texto, raiz: (True, "ok"))
    assert v.main(proyecto) == 0
    salida = capsys.readouterr().out
    assert "8 de 8 comprobaciones cumplidas" in salida
    for n in range(1, 9):
        assert f"PASA  README-{n} " in salida


def test_main_con_una_falla_sale_con_1_y_cuenta_siete(monkeypatch, proyecto, capsys):
    monkeypatch.setattr(v, "pruebas_ejecutan", lambda texto, raiz: (True, "ok"))
    texto = sin(README_BUENO, "## Decisiones técnicas\n")
    (proyecto / "README.md").write_text(texto, encoding="utf-8")
    assert v.main(proyecto) == 1
    salida = capsys.readouterr().out
    assert "FALLA README-1 secciones" in salida
    assert "7 de 8 comprobaciones cumplidas" in salida
