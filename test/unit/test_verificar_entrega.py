"""Bloque 38: verificar_entrega.py (ENT-1..ENT-7) sin Docker, sin red y sin tocar el repositorio real."""
import json
import sys
from pathlib import Path

import pytest

import verificar_entrega as ve

RAIZ = Path(__file__).resolve().parents[2]

CONFIG = {
    "services": {
        "api": {
            "image": "asistente/api:0.3",
            "depends_on": {"interfaz": {"condition": "service_started"}},
            "ports": [{"host_ip": "127.0.0.1", "published": "8000", "target": 8000}],
        },
        "interfaz": {
            "image": "asistente/interfaz:0.1",
            "ports": [{"host_ip": "127.0.0.1", "published": "8081", "target": 8000}],
        },
    }
}

README = """# Proyecto

## Requisitos
Docker.
## Configuración
`CLAUDE_API_KEY`, `GEMINI_API_KEY` y `ENTORNO`.
## Cómo arrancar
API: http://127.0.0.1:8000/docs e interfaz: http://127.0.0.1:8081. Usa `compose.yaml`.
## Cómo comprobar que funciona
`curl http://127.0.0.1:8000/salud`
## Cómo detener
`docker compose down`
## Problemas frecuentes
Nada.
"""

EJEMPLO = "CLAUDE_API_KEY=\nGEMINI_API_KEY=\nENTORNO=desarrollo\n"

NOMBRES = [
    "clon limpio",
    "configuración documentada",
    "arranque con un comando",
    "servicios sanos y alcanzables",
    "comportamiento verificable",
    "sin secretos y apagado limpio",
]


def revision(estados=None, hallazgos=None, cabecera=None, frase=True):
    estados = estados or ["PASA"] * 6
    lineas = cabecera if cabecera is not None else [
        "Revisor: Mira (agente de IA)",
        "Repositorio revisado: proyecto (commit abc1234)",
        "Fecha: 2026-12-03",
    ]
    lineas = list(lineas)
    if frase:
        lineas.append("Se siguió únicamente: README.md")
    lineas += ["", "## Resultado por criterio"]
    for n, (estado, nombre) in enumerate(zip(estados, NOMBRES), start=1):
        lineas.append(f"- VC-{n} ({nombre}): {estado} - evidencia del criterio {n}")
    lineas += ["", "## Hallazgos"]
    lineas += hallazgos if hallazgos is not None else ["Sin hallazgos"]
    return "\n".join(lineas) + "\n"


HALLAZGO = ["- Hallazgo 1 (VC-3): falta un paso en el README", "  Decisión: aceptado - se agrega el paso"]


def escribir(tmp_path, nombre, texto):
    ruta = tmp_path / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def con_config(monkeypatch, datos=CONFIG, codigo=0):
    llamadas = []

    def falso(argumentos):
        llamadas.append(list(argumentos))
        return codigo, json.dumps(datos) if datos is not None else "no es json", ""

    monkeypatch.setattr(ve, "correr", falso)
    return llamadas


def con_salida(monkeypatch, codigo, salida):
    llamadas = []

    def falso(argumentos):
        llamadas.append(list(argumentos))
        return codigo, salida, ""

    monkeypatch.setattr(ve, "correr", falso)
    return llamadas


# ---- ENT-1


def test_ent1_composicion_valida(monkeypatch):
    llamadas = con_config(monkeypatch)
    assert ve.composicion_valida() == (True, "servicios ['api', 'interfaz'] con depends_on")
    assert llamadas == [[ve.BINARIO, "compose", "config", "--format", "json"]]


def test_ent1_json_que_no_es_un_objeto(monkeypatch):
    con_config(monkeypatch, datos=[])
    assert ve.composicion_valida() == (False, "docker compose config no pudo leer compose.yaml")


def test_ent1_sin_poder_leer_la_composicion(monkeypatch):
    con_config(monkeypatch, codigo=1)
    assert ve.composicion_valida() == (False, "docker compose config no pudo leer compose.yaml")


def test_ent1_salida_que_no_es_json(monkeypatch):
    con_config(monkeypatch, datos=None)
    assert ve.composicion_valida() == (False, "docker compose config no pudo leer compose.yaml")


def test_ent1_sin_el_binario(monkeypatch):
    def sin_binario(argumentos, **opciones):
        raise FileNotFoundError(argumentos[0])

    monkeypatch.setattr(ve.subprocess, "run", sin_binario)
    assert ve.correr(["no-existe", "x"])[0] == 127
    assert ve.composicion_valida()[0] is False


def test_ent1_un_solo_servicio(monkeypatch):
    con_config(monkeypatch, {"services": {"api": CONFIG["services"]["api"]}})
    assert ve.composicion_valida() == (False, "hay 1 servicio(s) y se piden 2")


def test_ent1_imagen_con_latest(monkeypatch):
    datos = json.loads(json.dumps(CONFIG))
    datos["services"]["interfaz"]["image"] = "asistente/interfaz:latest"
    con_config(monkeypatch, datos)
    assert ve.composicion_valida() == (False, "imagen con latest en: ['interfaz']")


def test_ent1_sin_depends_on(monkeypatch):
    datos = json.loads(json.dumps(CONFIG))
    del datos["services"]["api"]["depends_on"]
    con_config(monkeypatch, datos)
    assert ve.composicion_valida() == (False, "ningun servicio declara depends_on")


# ---- ENT-2


def test_ent2_readme_con_las_seis_secciones(repo):
    escribir(repo, "README.md", README)
    assert ve.readme_con_secciones() == (True, "las 6 secciones estan")


def test_ent2_falta_una_seccion(repo):
    escribir(repo, "README.md", README.replace("## Cómo detener", "## Apagar"))
    assert ve.readme_con_secciones() == (False, "faltan secciones: ['Cómo detener']")


def test_ent2_un_titulo_de_tercer_nivel_no_cuenta(repo):
    escribir(repo, "README.md", README.replace("## Cómo detener", "### Cómo detener"))
    assert ve.readme_con_secciones() == (False, "faltan secciones: ['Cómo detener']")


def test_ent2_sin_readme(repo):
    assert ve.readme_con_secciones() == (False, "no existe README.md")


# ---- ENT-3


def test_ent3_variables_explicadas(repo):
    escribir(repo, "README.md", README)
    escribir(repo, ".env.example", EJEMPLO)
    assert ve.variables_documentadas() == (True, "el README explica ['CLAUDE_API_KEY', 'GEMINI_API_KEY', 'ENTORNO']")


def test_ent3_variable_sin_explicar(repo):
    escribir(repo, "README.md", README.replace("`GEMINI_API_KEY` y ", ""))
    escribir(repo, ".env.example", EJEMPLO)
    assert ve.variables_documentadas() == (False, "variables sin explicar en el README: ['GEMINI_API_KEY']")


def test_ent3_un_nombre_contenido_en_otro_no_cuenta(repo):
    escribir(repo, "README.md", README)
    escribir(repo, ".env.example", EJEMPLO + "API_KEY=\n")
    assert ve.variables_documentadas() == (False, "variables sin explicar en el README: ['API_KEY']")


def test_ent3_un_nombre_que_es_prefijo_de_otro_no_cuenta(repo):
    escribir(repo, "README.md", README)
    escribir(repo, ".env.example", EJEMPLO + "CLAUDE=\n")
    assert ve.variables_documentadas() == (False, "variables sin explicar en el README: ['CLAUDE']")


def test_ent3_sin_env_example(repo):
    escribir(repo, "README.md", README)
    assert ve.variables_documentadas() == (False, "falta .env.example o README.md")


# ---- ENT-4


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("usa `compose.yaml` y verificar_stack.py", ["compose.yaml", "verificar_stack.py"]),
        ("[guía](docs/guia.md)", ["docs/guia.md"]),
        ("mira https://ejemplo.test/a/b.py y http://127.0.0.1:8000/x.md", []),
        ("copia /tmp/algo.py al equipo", []),
        ("construye interfaz/Dockerfile y Dockerfile", ["Dockerfile", "interfaz/Dockerfile"]),
        ("test_*.py y console.anthropic.com", []),
        ("`.env` y `.env.example`", []),
        ("dos veces a.py y a.py", ["a.py"]),
    ],
)
def test_ent4_archivos_que_cita_el_texto(texto, esperado):
    assert ve.archivos_citados(texto) == esperado


def test_ent4_todos_existen(repo):
    escribir(repo, "README.md", "Usa `compose.yaml` y [la guía](docs/guia.md).")
    escribir(repo, "compose.yaml", "")
    escribir(repo, "docs/guia.md", "")
    assert ve.archivos_existentes() == (True, "existen los 2 archivos que cita")


def test_ent4_cita_un_archivo_que_no_existe(repo):
    escribir(repo, "README.md", "Usa `compose.yaml` y `verificar_todo.py`.")
    escribir(repo, "compose.yaml", "")
    assert ve.archivos_existentes() == (False, "el README cita archivos que no existen: ['verificar_todo.py']")


def test_ent4_sin_readme(repo):
    assert ve.archivos_existentes() == (False, "no existe README.md")


# ---- ENT-5


def test_ent5_puertos_documentados(repo, monkeypatch):
    escribir(repo, "README.md", README)
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (True, "el README documenta los puertos ['8000', '8081']")


def test_ent5_puerto_sin_documentar(repo, monkeypatch):
    escribir(repo, "README.md", README.replace("127.0.0.1:8081", "127.0.0.1"))
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (False, "puertos sin documentar: ['8081']")


def test_ent5_el_numero_suelto_no_basta(repo, monkeypatch):
    escribir(repo, "README.md", README.replace("http://127.0.0.1:8081", "el puerto 8081"))
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (False, "puertos sin documentar: ['8081']")


def test_ent5_sin_puertos_publicados(repo, monkeypatch):
    escribir(repo, "README.md", README)
    con_config(monkeypatch, {"services": {"api": {"image": "x:1"}, "interfaz": {"image": "y:1"}}})
    assert ve.puertos_documentados() == (False, "la composicion no publica ningun puerto")


def test_ent5_sin_composicion(repo, monkeypatch):
    escribir(repo, "README.md", README)
    con_config(monkeypatch, codigo=1)
    assert ve.puertos_documentados() == (False, "falta la composicion o README.md")


def test_ent5_sin_readme(repo, monkeypatch):
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (False, "falta la composicion o README.md")


def test_ent5_los_puertos_se_ordenan_como_numeros():
    datos = {"services": {"a": {"ports": [{"published": "8081"}, {"published": "900"}]}}}
    assert ve.puertos_publicados(datos) == [("", "900"), ("", "8081")]


def test_ent5_un_puerto_mas_largo_no_documenta_al_corto(repo, monkeypatch):
    escribir(repo, "README.md", README.replace("127.0.0.1:8000", "127.0.0.1:80001"))
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (False, "puertos sin documentar: ['8000']")


def test_ent5_una_direccion_mas_larga_no_documenta_la_corta(repo, monkeypatch):
    escribir(repo, "README.md", README.replace("127.0.0.1:8000", "9127.0.0.1:8000"))
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (False, "puertos sin documentar: ['8000']")


@pytest.mark.parametrize("cierre", ["", "/docs", ".", ",", ")"])
def test_ent5_el_puerto_puede_ir_seguido_de_ruta_o_puntuacion(repo, monkeypatch, cierre):
    escribir(repo, "README.md", README.replace("http://127.0.0.1:8000/docs", "http://127.0.0.1:8000" + cierre).replace("`curl http://127.0.0.1:8000/salud`", "nada"))
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (True, "el README documenta los puertos ['8000', '8081']")


@pytest.mark.parametrize("antes", ["9", "a", "0."])
def test_ent5_nada_pegado_antes_de_la_direccion(repo, monkeypatch, antes):
    escribir(repo, "README.md", README.replace("127.0.0.1:8000", antes + "127.0.0.1:8000"))
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (False, "puertos sin documentar: ['8000']")


def test_ent5_la_direccion_se_compara_literal(repo, monkeypatch):
    escribir(repo, "README.md", README.replace("127.0.0.1:8000", "127x0x0x1:8000"))
    con_config(monkeypatch)
    assert ve.puertos_documentados() == (False, "puertos sin documentar: ['8000']")


def test_ent5_sin_direccion_basta_cualquier_texto_antes_de_los_dos_puntos(repo, monkeypatch):
    escribir(repo, "README.md", README + "\nlocalhost:9000\n")
    con_config(monkeypatch, {"services": {"a": {"ports": [{"published": "9000", "target": 80}]}}})
    assert ve.puertos_documentados() == (True, "el README documenta los puertos ['9000']")


def test_ent5_sin_direccion_el_numero_sin_dos_puntos_no_basta(repo, monkeypatch):
    escribir(repo, "README.md", README + "\nel puerto 9000\n")
    con_config(monkeypatch, {"services": {"a": {"ports": [{"published": "9000", "target": 80}]}}})
    assert ve.puertos_documentados() == (False, "puertos sin documentar: ['9000']")


def test_ent5_ignora_los_puertos_que_no_vienen_normalizados():
    datos = {"services": {"a": {"ports": ["8000:8000", {"published": "9000"}]}}}
    assert ve.puertos_publicados(datos) == [("", "9000")]


def test_ent5_puerto_sin_direccion_se_busca_con_dos_puntos(repo, monkeypatch):
    escribir(repo, "README.md", README + "\nEscucha en :9000\n")
    con_config(monkeypatch, {"services": {"a": {"ports": [{"published": "9000", "target": 80}]}}})
    assert ve.puertos_documentados() == (True, "el README documenta los puertos ['9000']")


# ---- ENT-6


def test_ent6_revision_valida(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision())
    assert ve.revision_valida() == (True, "6 criterios y 0 hallazgos")


def test_ent6_cuenta_los_hallazgos(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=HALLAZGO))
    assert ve.revision_valida() == (True, "6 criterios y 1 hallazgos")


def test_ent6_sin_archivo(repo):
    assert ve.revision_valida() == (False, "no existe docs/verificacion_cruzada.md")


@pytest.mark.parametrize("campo", ["Revisor", "Repositorio revisado", "Fecha"])
def test_ent6_falta_un_campo_de_la_cabecera(repo, campo):
    cabecera = [l for l in revision().splitlines()[:3] if not l.startswith(campo)]
    escribir(repo, "docs/verificacion_cruzada.md", revision(cabecera=cabecera))
    assert ve.revision_valida() == (False, f"falta '{campo}:'")


def test_ent6_falta_la_frase_de_que_solo_se_siguio_el_readme(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(frase=False))
    assert ve.revision_valida() == (False, "falta 'Se siguió únicamente: README.md'")


def test_ent6_criterio_con_estado_invalido(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(estados=["PASA", "PENDIENTE"] + ["PASA"] * 4))
    assert ve.revision_valida() == (False, "VC-2 sin resultado PASA o FALLA")


def test_ent6_criterio_sin_nombre_entre_parentesis(repo):
    texto = revision().replace("- VC-4 (servicios sanos y alcanzables): PASA", "- VC-4: PASA")
    escribir(repo, "docs/verificacion_cruzada.md", texto)
    assert ve.revision_valida() == (False, "VC-4 sin resultado PASA o FALLA")


def test_ent6_decision_invalida(repo):
    mal = ["- Hallazgo 1 (VC-3): falta un paso", "  Decisión: pendiente - lo veo luego"]
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=mal))
    assert ve.revision_valida() == (False, "decision invalida: pendiente")


@pytest.mark.parametrize("decision", ["aceptado", "rechazado", "aplazado"])
def test_ent6_las_tres_decisiones_validas(repo, decision):
    ok = ["- Hallazgo 1 (VC-3): falta un paso", f"  Decisión: {decision} - motivo"]
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=ok))
    assert ve.revision_valida()[0] is True


def test_ent6_criterio_en_falla_sin_hallazgo(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(estados=["PASA", "PASA", "FALLA"] + ["PASA"] * 3, hallazgos=["Sin hallazgos"]))
    assert ve.revision_valida() == (False, "VC-3 falla y no tiene hallazgo")


def test_ent6_criterio_en_falla_con_su_hallazgo(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(estados=["PASA", "PASA", "FALLA"] + ["PASA"] * 3, hallazgos=HALLAZGO))
    assert ve.revision_valida() == (True, "6 criterios y 1 hallazgos")


def test_ent6_sin_hallazgos_ni_la_frase(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=["(nada)"]))
    assert ve.revision_valida() == (False, "sin hallazgos ni la frase 'Sin hallazgos'")


def test_ent6_la_frase_entre_comillas_invertidas_no_basta(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=["Si no hay hallazgos, escribe `Sin hallazgos`."]))
    assert ve.revision_valida() == (False, "sin hallazgos ni la frase 'Sin hallazgos'")


def test_ent6_la_frase_en_su_propia_linea_con_espacios_finales_basta(repo):
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=["Sin hallazgos   "]))
    assert ve.revision_valida() == (True, "6 criterios y 0 hallazgos")


def test_ent6_la_plantilla_completada_sin_hallazgos_no_pasa(repo):
    plantilla = (RAIZ / "docs" / "plantilla_verificacion_cruzada.md").read_text(encoding="utf-8")
    sin_ejemplo = "\n".join(
        l for l in plantilla.splitlines() if not l.startswith("- Hallazgo 1") and not l.startswith("  Decisión:")
    )
    escribir(repo, "docs/verificacion_cruzada.md", sin_ejemplo.replace("PENDIENTE", "PASA"))
    assert ve.revision_valida() == (False, "sin hallazgos ni la frase 'Sin hallazgos'")


@pytest.mark.parametrize("linea", ["Esto no es Sin hallazgos", "Sin hallazgos todavia"])
def test_ent6_la_frase_debe_ocupar_toda_la_linea(repo, linea):
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=[linea]))
    assert ve.revision_valida() == (False, "sin hallazgos ni la frase 'Sin hallazgos'")


def test_ent6_la_decision_debe_ir_en_la_linea_siguiente(repo):
    separados = ["- Hallazgo 1 (VC-3): falta un paso", "  Pasos: uno", "  Decisión: aceptado - motivo"]
    escribir(repo, "docs/verificacion_cruzada.md", revision(hallazgos=separados))
    assert ve.revision_valida() == (False, "sin hallazgos ni la frase 'Sin hallazgos'")


def test_ent6_junta_todos_los_errores(repo):
    # el caso de la clase: un criterio sin resultado, una decision invalida y un criterio en FALLA sin hallazgo
    texto = revision(estados=["PENDIENTE", "PASA", "FALLA"] + ["PASA"] * 3, hallazgos=["- Hallazgo 1 (VC-2): x", "  Decisión: pendiente - luego"])
    escribir(repo, "docs/verificacion_cruzada.md", texto)
    assert ve.revision_valida() == (
        False,
        "VC-1 sin resultado PASA o FALLA; decision invalida: pendiente; VC-3 falla y no tiene hallazgo",
    )


# ---- ENT-7


def test_ent7_cinco_de_cinco_con_la_imagen(monkeypatch):
    llamadas = con_salida(monkeypatch, 0, "PASA  SEC-5 imagen sin secretos -> x\n\n5 de 5 comprobaciones cumplidas\n")
    assert ve.sin_secretos() == (True, "5 de 5 comprobaciones cumplidas")
    assert llamadas == [[sys.executable, "buscar_secretos.py", ve.IMAGEN_API]]


def test_ent7_sec5_omitida_no_basta(monkeypatch):
    con_salida(monkeypatch, 0, "\n4 de 5 comprobaciones cumplidas (1 omitida, sin revisar)\n")
    ok, evidencia = ve.sin_secretos()
    assert ok is False
    assert "SEC-5 no se reviso" in evidencia and ve.IMAGEN_API in evidencia


def test_ent7_una_comprobacion_falla(monkeypatch):
    con_salida(monkeypatch, 1, "\n4 de 5 comprobaciones cumplidas\n")
    ok, evidencia = ve.sin_secretos()
    assert ok is False
    assert evidencia.startswith("4 de 5 comprobaciones cumplidas")


def test_ent7_codigo_distinto_de_cero_con_resumen_limpio_falla(monkeypatch):
    con_salida(monkeypatch, 1, "\n5 de 5 comprobaciones cumplidas\n")
    assert ve.sin_secretos()[0] is False


def test_ent7_sin_salida(monkeypatch):
    con_salida(monkeypatch, 1, "")
    ok, evidencia = ve.sin_secretos()
    assert ok is False
    assert evidencia.startswith("buscar_secretos.py fallo")


# ---- ejecutor


def _todo_pasa(monkeypatch):
    monkeypatch.setattr(ve, "COMPROBACIONES", [(i, d, lambda: (True, "ok")) for i, d, _ in ve.COMPROBACIONES])


def test_las_siete_comprobaciones_tienen_sus_ids():
    assert [i for i, _, _ in ve.COMPROBACIONES] == [f"ENT-{n}" for n in range(1, 8)]


def test_ejecutar_con_todo_cumplido(monkeypatch, capsys):
    _todo_pasa(monkeypatch)
    assert ve.ejecutar() is True
    salida = capsys.readouterr().out
    assert "PASA  ENT-1 composicion con dos servicios -> ok" in salida
    assert salida.rstrip().endswith("7 de 7 comprobaciones cumplidas")


def test_ejecutar_con_una_que_falla(monkeypatch, capsys):
    comprobaciones = [(i, d, lambda: (True, "ok")) for i, d, _ in ve.COMPROBACIONES]
    comprobaciones[3] = ("ENT-4", "archivos citados existen", lambda: (False, "falta uno"))
    monkeypatch.setattr(ve, "COMPROBACIONES", comprobaciones)
    assert ve.ejecutar() is False
    salida = capsys.readouterr().out
    assert "FALLA ENT-4 archivos citados existen -> falta uno" in salida
    assert salida.rstrip().endswith("6 de 7 comprobaciones cumplidas")


def test_una_excepcion_cuenta_como_falla_y_no_corta_el_resto(monkeypatch, capsys):
    def rota():
        raise RuntimeError("boom")

    comprobaciones = [(i, d, lambda: (True, "ok")) for i, d, _ in ve.COMPROBACIONES]
    comprobaciones[0] = ("ENT-1", "composicion con dos servicios", rota)
    monkeypatch.setattr(ve, "COMPROBACIONES", comprobaciones)
    assert ve.ejecutar() is False
    salida = capsys.readouterr().out
    assert "FALLA ENT-1 composicion con dos servicios -> error: RuntimeError('boom')" in salida
    assert "PASA  ENT-7" in salida


def test_main_codigos_de_salida(monkeypatch, capsys):
    _todo_pasa(monkeypatch)
    assert ve.main([]) == 0
    assert ve.main(["--algo"]) == 2
    assert "uso: python verificar_entrega.py" in capsys.readouterr().out
    monkeypatch.setattr(ve, "ejecutar", lambda: False)
    assert ve.main([]) == 1


# ---- plantilla


def test_la_plantilla_existe_y_no_pasa_ent6(repo):
    plantilla = (RAIZ / "docs" / "plantilla_verificacion_cruzada.md").read_text(encoding="utf-8")
    for n in range(1, 7):
        assert f"- VC-{n} (" in plantilla
    assert "Decisión: aceptado|rechazado|aplazado" in plantilla
    escribir(repo, "docs/verificacion_cruzada.md", plantilla)
    ok, evidencia = ve.revision_valida()
    assert ok is False
    assert "VC-1 sin resultado PASA o FALLA" in evidencia
