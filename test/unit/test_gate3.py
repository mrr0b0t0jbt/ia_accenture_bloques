"""Pruebas de rubrica_gate3.py y verificar_gate3.py: sin ejecutar ninguna fuente."""

from pathlib import Path

import pytest

import rubrica_gate3 as r
import verificar_gate3 as g

DOCKER = ["stack", "compose", "ejecucion", "registro", "imagen"]


def perfectos():
    return {f: (4, 4) for f in g.FUENTES}


# --- la rubrica como datos -------------------------------------------------


def test_los_pesos_suman_cien_y_son_ocho_criterios():
    assert [c["id"] for c in r.CRITERIOS] == [f"C{i}" for i in range(1, 9)]
    assert sum(c["peso"] for c in r.CRITERIOS) == 100
    assert r.UMBRAL == 60


def test_toda_fuente_de_la_rubrica_tiene_orden_y_viceversa():
    usadas = {f for c in r.CRITERIOS for f in c["fuentes"]}
    usadas |= {f for nc in r.NO_COMPENSABLES for f in nc["fuentes"]}
    assert usadas == set(g.FUENTES)


def test_cada_criterio_y_cada_no_compensable_tiene_su_evidencia():
    for c in r.CRITERIOS:
        assert c["fuentes"], c["id"]
    for nc in r.NO_COMPENSABLES:
        assert nc["fuentes"] or "evaluador" in nc, nc["id"]


def test_cada_orden_apunta_a_un_archivo_que_existe():
    for nombre, (orden, _) in g.FUENTES.items():
        if "pytest" in orden:
            rutas = [a for a in orden if a.startswith("test/")]
            assert rutas or nombre == "pytest"
            assert all(Path(a).is_file() for a in rutas), nombre
        else:
            assert Path(orden[1]).is_file(), nombre


def test_solo_las_fuentes_de_contenedores_piden_docker_y_van_al_final():
    pide = [n for n, (_, d) in g.FUENTES.items() if d]
    assert pide == DOCKER
    assert list(g.FUENTES)[-len(DOCKER):] == DOCKER
    assert g.FUENTES["stack"][1] and list(g.FUENTES).index("stack") < \
        list(g.FUENTES).index("ejecucion")


def test_la_imagen_es_la_que_exige_verificar_entrega():
    import verificar_entrega

    assert g.IMAGEN == verificar_entrega.IMAGEN_API
    assert g.FUENTES["imagen"][0][-1] == g.IMAGEN


def test_los_entregables_existen_en_el_proyecto():
    assert g.entregables_que_faltan() == []


# --- leer cifras -----------------------------------------------------------


@pytest.mark.parametrize("salida,codigo,esperado", [
    ("8 de 8 comprobaciones cumplidas\n", 0, (8, 8)),
    ("5 de 6 comprobaciones cumplidas\n", 1, (5, 6)),
    ("7 de 7 reglas cumplidas\n", 0, (7, 7)),
    ("3 de 5 pasos cumplidos\n", 1, (3, 5)),
    ("18 de 18 comprobaciones cumplidas, 3 limitacion(es) declarada(s)\n",
     0, (18, 18)),
])
def test_leer_cifras_de_los_verificadores(salida, codigo, esperado):
    assert g.leer_cifras(salida, codigo) == esperado


def test_una_cuenta_completa_con_codigo_distinto_de_cero_resta_uno():
    assert g.leer_cifras("8 de 8 comprobaciones cumplidas\n", 1) == (8, 9)


def test_sin_cuenta_manda_el_codigo_de_salida():
    assert g.leer_cifras("Ficha verificada\n", 0) == (1, 1)
    assert g.leer_cifras("Traceback...\n", 1) == (0, 1)


def test_una_comprobacion_omitida_no_cuenta_como_fallo_ni_como_cumplida():
    salida = "4 de 5 comprobaciones cumplidas (1 omitida, sin revisar)\n"
    assert g.leer_cifras(salida, 0) == (4, 4)
    dos = "3 de 5 comprobaciones cumplidas (2 omitidas, sin revisar)\n"
    assert g.leer_cifras(dos, 0) == (3, 3)
    fallo = "3 de 5 comprobaciones cumplidas (1 omitida, sin revisar)\n"
    assert g.leer_cifras(fallo, 1) == (3, 4)


def test_las_cifras_de_pytest_suman_pasadas_fallidas_y_errores():
    salida = "2 failed, 120 passed, 1 skipped, 1 error in 3.00s"
    assert g.leer_cifras(salida, 1, es_pytest=True) == (120, 123)
    assert g.leer_cifras("105 passed, 14 warnings in 1.8s", 0, True) == (
        105, 105)
    assert g.leer_cifras("no collected", 5, True) == (0, 1)


def test_la_primera_causa_toma_la_linea_de_falla_y_sus_continuaciones():
    salida = (
        "PASA  a -> ok\n"
        "FALLA frio -> 4 de 5: FRIO-3 pruebas -> 2 failed\n"
        "      skipped in 0.80s\n"
        "otra linea\n"
    )
    assert g.primera_causa(salida, 1) == (
        "frio -> 4 de 5: FRIO-3 pruebas -> 2 failed skipped in 0.80s"
    )
    assert g.primera_causa("FAILED test_x.py::t - assert 1\n", 1) == (
        "test_x.py::t - assert 1"
    )


def test_sin_linea_de_falla_la_causa_es_la_ultima_o_vacia():
    assert g.primera_causa("a\nultima\n\n", 1) == "ultima"
    assert g.primera_causa("a\nultima\n", 0) == ""


# --- puntaje ----------------------------------------------------------------


def test_con_todo_cumplido_el_puntaje_es_cien():
    filas = g.puntuar(perfectos())
    assert sum(p for _, p, _ in filas) == 100


def test_una_fuente_a_medias_resta_solo_su_parte():
    resultados = perfectos()
    resultados["readme"] = (4, 8)
    por_id = {c["id"]: p for c, p, _ in g.puntuar(resultados)}
    assert por_id["C7"] == 5 * (0.5 + 1) / 2
    assert por_id["C1"] == 10


def test_un_criterio_sin_evidencia_vale_cero():
    resultados = {
        f: v for f, v in perfectos().items()
        if f not in ("readme", "transferencia")
    }
    filas = {c["id"]: (p, e) for c, p, e in g.puntuar(resultados)}
    assert filas["C7"] == (0.0, "sin evidencia")


def test_una_fuente_omitida_no_pesa_en_su_criterio():
    resultados = {f: v for f, v in perfectos().items() if f not in DOCKER}
    por_id = {c["id"]: p for c, p, _ in g.puntuar(resultados)}
    assert por_id["C2"] == 25
    assert por_id["C6"] == 10


def test_la_evidencia_lista_cada_fuente_con_su_cuenta():
    resultados = perfectos()
    resultados["readme"] = (7, 8)
    evidencia = {c["id"]: e for c, _, e in g.puntuar(resultados)}
    assert evidencia["C7"] == "readme 7/8, transferencia 4/4"


# --- lo que no se compensa ---------------------------------------------------


def test_un_secreto_expuesto_no_se_compensa_con_el_resto():
    resultados = perfectos()
    resultados["secretos"] = (4, 5)
    fallan = g.no_compensables_que_fallan(resultados)
    assert [nc["id"] for nc, _ in fallan] == ["NC-4"]
    assert g.decidir(95.0, fallan, [])[0] == "NO APRUEBA"


def test_un_secreto_en_la_imagen_tambien_rompe_nc4():
    resultados = perfectos()
    resultados["imagen"] = (4, 5)
    fallan = g.no_compensables_que_fallan(resultados)
    assert fallan[0][1] == "falla imagen"


def test_sin_evidencia_de_un_no_compensable_tambien_falla():
    resultados = perfectos()
    del resultados["secretos"], resultados["imagen"]
    fallan = g.no_compensables_que_fallan(resultados)
    assert "sin evidencia" in fallan[0][1]
    # lo que solo confirma el evaluador no lo decide ningun programa
    assert "NC-3" not in [nc["id"] for nc, _ in fallan]
    assert [i for i, _ in g.confirma_el_evaluador()] == ["NC-3", "NC-4"]


def test_nc1_nombra_las_fuentes_que_rompen_la_ejecucion_de_punta_a_punta():
    resultados = perfectos()
    resultados["frio"] = (4, 5)
    resultados["demo"] = (7, 8)
    fallan = g.no_compensables_que_fallan(resultados)
    assert fallan[0][0]["id"] == "NC-1"
    assert fallan[0][1] == "falla frio, demo"


def test_un_servicio_roto_rompe_nc2_aunque_el_puntaje_sea_alto():
    resultados = perfectos()
    resultados["servicio"] = (3, 5)
    fallan = g.no_compensables_que_fallan(resultados)
    assert [nc["id"] for nc, _ in fallan] == ["NC-2"]


# --- decision y nota -----------------------------------------------------------


def test_la_decision_sigue_el_orden_no_compensables_umbral_omitidas():
    nc = [({"id": "NC-4"}, "falla secretos")]
    assert g.decidir(100.0, nc, ["stack"])[0] == "NO APRUEBA"
    assert "no compensable" in g.decidir(100.0, nc, [])[1]
    assert g.decidir(59.9, [], [])[0] == "NO APRUEBA"
    assert "60" in g.decidir(59.9, [], [])[1]
    assert g.decidir(60.0, [], ["stack"])[0] == "PROVISIONAL"
    assert "stack" in g.decidir(60.0, [], ["stack"])[1]
    assert g.decidir(60.0, [], [])[0] == "APRUEBA"


def test_la_nota_es_cuatro_en_el_umbral_y_siete_con_cien():
    assert g.nota(0) == 1.0
    assert g.nota(30) == pytest.approx(2.5)
    assert g.nota(59.99) < 4.0
    assert g.nota(60) == 4.0
    assert g.nota(80) == pytest.approx(5.5)
    assert g.nota(100) == pytest.approx(7.0)


def test_la_huella_cambia_con_la_evidencia():
    a = {"x": (1, 1)}
    assert g.huella(a) == g.huella({"x": (1, 1)})
    assert g.huella(a) != g.huella({"x": (0, 1)})


# --- entregables -------------------------------------------------------------


def test_un_entregable_ausente_se_nombra(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    faltan = dict(g.entregables_que_faltan())
    assert set(faltan) == {n for n, _ in r.ENTREGABLES}
    (tmp_path / "README.md").write_text("x", encoding="utf-8")
    faltan = dict(g.entregables_que_faltan())
    assert "README tecnico" not in faltan
    assert faltan["Presentacion ejecutiva"] == ["docs/defensa.md"]


# --- ejecutar una fuente -----------------------------------------------------


class Salida:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


def test_correr_una_fuente_lee_sus_cifras_y_da_la_causa(monkeypatch):
    llamado = {}

    def falso(orden, **kw):
        llamado.update(orden=orden, **kw)
        return Salida(
            "FALLA PASO-3 x -> mal\n\n7 de 8 comprobaciones cumplidas\n",
            returncode=1,
        )

    monkeypatch.setattr(g.subprocess, "run", falso)
    assert g.correr_fuente("demo") == (7, 8, "PASO-3 x -> mal")
    assert llamado["orden"][1:] == ["ensayo_demo.py"]
    assert llamado["timeout"] == g.TOPE_DE_UNA_FUENTE


def test_una_fuente_que_cumple_no_lleva_causa(monkeypatch):
    monkeypatch.setattr(
        g.subprocess, "run",
        lambda orden, **kw: Salida("8 de 8 comprobaciones cumplidas\n"),
    )
    assert g.correr_fuente("readme") == (8, 8, "")


def test_una_fuente_de_pytest_usa_el_conteo_de_pytest(monkeypatch):
    monkeypatch.setattr(
        g.subprocess, "run",
        lambda orden, **kw: Salida("3 failed, 100 passed in 1s\n", "", 1),
    )
    cumplidas, total, causa = g.correr_fuente("pytest")
    assert (cumplidas, total) == (100, 103)
    assert causa


def test_una_fuente_que_tarda_demasiado_falla_con_su_causa(monkeypatch):
    def lenta(orden, **kw):
        raise g.subprocess.TimeoutExpired(orden, kw["timeout"])

    monkeypatch.setattr(g.subprocess, "run", lenta)
    assert g.correr_fuente("frio") == (
        0, 1, f"tardo mas de {g.TOPE_DE_UNA_FUENTE} s"
    )


def test_el_entorno_de_las_fuentes_lleva_pythonpath_y_quita_docker_bin(
    monkeypatch,
):
    monkeypatch.setenv("DOCKER_BIN", "/usr/sbin/podman")
    monkeypatch.setenv("PYTHONPATH", "otra")
    monkeypatch.delenv("COMPOSE_FILE", raising=False)
    sin = g.entorno_de_las_fuentes(False)
    assert sin["PYTHONPATH"] == "src:."
    assert sin["PYTHONUTF8"] == "1"
    assert "DOCKER_BIN" not in sin
    assert "COMPOSE_FILE" not in sin
    con = g.entorno_de_las_fuentes(True)
    assert con["COMPOSE_FILE"] == g.COMPOSE_SIMULADO


def test_un_compose_file_ya_definido_no_se_pisa(monkeypatch):
    monkeypatch.setenv("COMPOSE_FILE", "compose.yaml")
    assert g.entorno_de_las_fuentes(True)["COMPOSE_FILE"] == "compose.yaml"


# --- contenedores --------------------------------------------------------------


def test_bajar_y_levantar_usan_docker_compose_con_la_composicion_simulada(
    monkeypatch,
):
    vistos = []

    def falso(orden, **kw):
        vistos.append((orden, kw["env"].get("COMPOSE_FILE")))
        return Salida("", "", 0)

    monkeypatch.delenv("COMPOSE_FILE", raising=False)
    monkeypatch.setattr(g.subprocess, "run", falso)
    g.bajar()
    assert g.levantar() == ""
    assert vistos[0][0] == ["docker", "compose", "down"]
    assert vistos[1][0][:3] == ["docker", "compose", "up"]
    assert "--wait" in vistos[1][0] and "--build" in vistos[1][0]
    assert {v[1] for v in vistos} == {g.COMPOSE_SIMULADO}


def test_levantar_devuelve_la_ultima_linea_si_falla(monkeypatch):
    monkeypatch.setattr(
        g.subprocess, "run",
        lambda orden, **kw: Salida("a\n", "x" * 200 + "\n", 1),
    )
    assert g.levantar() == "x" * 150
    monkeypatch.setattr(
        g.subprocess, "run", lambda orden, **kw: Salida("", "", 1)
    )
    assert g.levantar() == "sin mensaje"


@pytest.fixture
def secuencia(monkeypatch):
    eventos = []
    monkeypatch.setattr(g, "bajar", lambda: eventos.append("bajar"))
    monkeypatch.setattr(
        g, "levantar", lambda: eventos.append("levantar") or ""
    )

    def fuente(nombre, con_docker=False):
        eventos.append(nombre)
        return 4, 4, ""

    monkeypatch.setattr(g, "correr_fuente", fuente)
    return eventos


def test_sin_docker_se_omiten_las_cinco_fuentes_de_contenedores(
    secuencia, capsys,
):
    resultados, omitidas = g.correr_todas(False)
    assert omitidas == DOCKER
    assert set(resultados) == set(g.FUENTES) - set(DOCKER)
    assert "bajar" not in secuencia and "levantar" not in secuencia
    assert capsys.readouterr().out.count("OMITE") == 5


def test_con_docker_baja_al_inicio_levanta_tras_stack_y_baja_al_final(
    secuencia,
):
    resultados, omitidas = g.correr_todas(True)
    assert omitidas == []
    assert set(resultados) == set(g.FUENTES)
    assert secuencia[0] == "bajar" and secuencia[-1] == "bajar"
    assert secuencia[secuencia.index("stack") + 1] == "levantar"
    assert secuencia.count("levantar") == 1
    assert secuencia.index("frio") < secuencia.index("stack")
    assert secuencia.index("registro") < len(secuencia) - 1


def test_con_docker_apaga_todo_aunque_una_fuente_explote(
    monkeypatch, secuencia,
):
    def explota(nombre, con_docker=False):
        raise RuntimeError("fallo")

    monkeypatch.setattr(g, "correr_fuente", explota)
    with pytest.raises(RuntimeError):
        g.correr_todas(True)
    assert secuencia == ["bajar", "bajar"]


def test_si_no_se_pudo_levantar_se_dice(monkeypatch, secuencia, capsys):
    monkeypatch.setattr(g, "levantar", lambda: "puerto ocupado")
    g.correr_todas(True)
    assert "FALLA levantar -> puerto ocupado" in capsys.readouterr().out


# --- main y el informe -----------------------------------------------------------


@pytest.fixture
def todo(monkeypatch, tmp_path):
    """main() con las fuentes cumplidas y el informe en tmp_path."""
    monkeypatch.setattr(g, "INFORME", tmp_path / "gate3.md")
    monkeypatch.setattr(g, "entregables_que_faltan", lambda: [])
    resultados = {"valor": perfectos()}
    monkeypatch.setattr(
        g, "correr_todas",
        lambda con_docker: (resultados["valor"], [] if con_docker else DOCKER),
    )
    return resultados


def test_sin_docker_el_resultado_es_provisional_con_codigo_dos(todo, capsys):
    assert g.main([]) == 2
    salida = capsys.readouterr().out
    assert "Puntaje: 100.0 de 100" in salida
    assert "Nota: 7.0" in salida
    assert "PROVISIONAL" in salida
    assert "EVALUA NC-3" in salida and "EVALUA NC-4" in salida


def test_con_docker_y_todo_cumplido_aprueba_con_codigo_cero(todo, capsys):
    assert g.main(["--con-docker"]) == 0
    assert "APRUEBA" in capsys.readouterr().out


def test_un_no_compensable_roto_da_codigo_uno_aunque_el_puntaje_sea_alto(
    todo, capsys,
):
    todo["valor"]["secretos"] = (4, 5)
    assert g.main(["--con-docker"]) == 1
    salida = capsys.readouterr().out
    assert "FALLA NC-4" in salida
    assert "NO APRUEBA" in salida


def test_un_entregable_ausente_corta_antes_de_ejecutar_nada(
    monkeypatch, capsys,
):
    monkeypatch.setattr(
        g, "entregables_que_faltan",
        lambda: [("README tecnico", ["README.md"])],
    )

    def no_debe_correr(con_docker):
        raise AssertionError("no debe ejecutar fuentes")

    monkeypatch.setattr(g, "correr_todas", no_debe_correr)
    assert g.main([]) == 1
    salida = capsys.readouterr().out
    assert "FALTA README tecnico -> README.md" in salida
    assert "1 de 5 entregables incompletos" in salida


def test_escribir_guarda_el_informe_con_sus_secciones(todo):
    assert g.main(["--escribir"]) == 2
    texto = g.INFORME.read_text(encoding="utf-8")
    for seccion in ("# Informe del Gate 3", "## Criterios",
                    "## No compensables", "## Lo que confirma el evaluador",
                    "## Entregables", "## Lo que este informe no demuestra"):
        assert seccion in texto
    assert "Modo: sin Docker" in texto
    assert "Contenedores:" not in texto
    assert "Resultado: PROVISIONAL" in texto
    assert "| NC-3 |" in texto and "lo confirma el evaluador" in texto
    assert "agente de QA" in texto


def test_el_informe_con_docker_dice_con_que_motor_se_midio(
    todo, monkeypatch,
):
    monkeypatch.setenv("DOCKER_HOST", "unix:///tmp/x.sock")
    g.main(["--con-docker", "--escribir"])
    texto = g.INFORME.read_text(encoding="utf-8")
    assert "Modo: con Docker" in texto
    assert "Contenedores: DOCKER_HOST=unix:///tmp/x.sock" in texto
    assert "Resultado: APRUEBA" in texto
    monkeypatch.delenv("DOCKER_HOST")
    assert g.motor_de_contenedores() == "docker del sistema"


def test_sin_escribir_no_se_crea_el_informe(todo):
    g.main([])
    assert not g.INFORME.exists()


def test_el_informe_marca_el_no_compensable_que_falla(todo):
    todo["valor"]["servicio"] = (3, 5)
    g.main(["--con-docker", "--escribir"])
    texto = g.INFORME.read_text(encoding="utf-8")
    assert "| NC-2 | El servicio expone endpoints funcionales y validados " \
        "| falla servicio |" in texto
    assert "Resultado: NO APRUEBA" in texto


# --- huecos cerrados tras el pase de mutantes ------------------------------------


def test_una_fuente_que_cumple_no_arrastra_causa_aunque_el_codigo_no_sea_cero(
    monkeypatch,
):
    monkeypatch.setattr(
        g.subprocess, "run",
        lambda orden, **kw: Salida("100 passed in 1s\nruido final\n", "", 1),
    )
    assert g.correr_fuente("pytest") == (100, 100, "")


def test_el_informe_distingue_lo_que_cumple_de_lo_que_confirma_el_evaluador(
    todo,
):
    g.main(["--con-docker", "--escribir"])
    texto = g.INFORME.read_text(encoding="utf-8")
    assert "| NC-1 | La solucion se ejecuta de punta a punta en el entorno " \
        "contenerizado | cumple |" in texto
    assert "| NC-3 | La demo se ejecuta en vivo sobre la solucion " \
        "construida, no sobre material grabado | " \
        "lo confirma el evaluador |" in texto
    assert "| NC-4 | Sin credenciales ni datos reales en el repositorio " \
        "ni en el corpus | cumple |" in texto


def test_la_imagen_pesa_en_el_criterio_de_seguridad():
    resultados = perfectos()
    resultados["imagen"] = (0, 5)
    por_id = {c["id"]: p for c, p, _ in g.puntuar(resultados)}
    assert por_id["C6"] == pytest.approx(10 * 3 / 4)


def test_sin_el_respaldo_de_la_demo_falta_el_entregable_de_la_demo(
    tmp_path, monkeypatch,
):
    for _, archivos in r.ENTREGABLES:
        for a in archivos:
            ruta = tmp_path / a
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text("x", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert g.entregables_que_faltan() == []
    (tmp_path / "docs/demo_respaldo.md").unlink()
    assert g.entregables_que_faltan() == [
        ("Demo en vivo", ["docs/demo_respaldo.md"])
    ]
