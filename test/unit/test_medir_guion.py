"""Pruebas de medir_guion.py: cada regla falla cuando el guion se estropea."""

import re

import pytest

import medir_guion as m

TEXTO = m.GUION.read_text(encoding="utf-8")
DICE = int(re.search(r"(\d+)\s+pruebas", TEXTO).group(1))


def sin_linea(texto, fragmento):
    assert fragmento in texto
    return texto.replace(fragmento, "", 1)


def test_el_guion_del_proyecto_cumple_las_reglas_baratas():
    for regla in (
        m.secciones_y_tiempo, m.palabras_por_seccion,
        m.identificadores, m.riesgos_mayores, m.diapositivas,
        m.demo_coincide, m.pendientes_y_secretos,
    ):
        ok, evidencia = regla(TEXTO)
        assert ok, evidencia


def test_las_secciones_se_leen_en_orden():
    claves = [c for c, _, _ in m.secciones_del_guion(TEXTO)]
    assert claves == list(m.CLAVES)
    assert sum(minutos for _, minutos, _ in m.secciones_del_guion(TEXTO)) == 8


def test_una_seccion_que_no_cabe_en_su_tiempo_falla():
    largo = TEXTO.replace(
        "## 2. Arquitectura",
        "Otra frase de relleno. " * 12 + "\n\n## 2. Arquitectura",
    )
    ok, evidencia = m.palabras_por_seccion(largo)
    assert not ok
    assert "problema" in evidencia


def test_una_seccion_justo_en_su_tope_pasa_y_con_una_palabra_mas_falla():
    cuerpo = " ".join(["palabra"] * 130)
    justo = f"## 1. Problema (1 min)\n{cuerpo}\n"
    assert m.palabras_por_seccion(justo)[0]
    ok, evidencia = m.palabras_por_seccion(justo + "mas\n")
    assert not ok
    assert "131 palabras y caben 130" in evidencia


def test_la_demo_no_cuenta_palabras_y_sin_secciones_no_pasa_en_vacio():
    solo_demo = "## 4. Demo (2 min)\n" + "palabra " * 500
    ok, _ = m.palabras_por_seccion(solo_demo)
    assert not ok
    assert not m.palabras_por_seccion("sin secciones")[0]
    con_demo_larga = TEXTO.replace(
        "## 4. Demo (2 min)\n", "## 4. Demo (2 min)\n" + "palabra " * 500 + "\n"
    )
    ok, evidencia = m.palabras_por_seccion(con_demo_larga)
    assert ok, evidencia
    assert "demo" not in evidencia


def test_lo_que_no_se_dice_en_voz_alta_no_ocupa_tiempo():
    cuerpo = "Hola mundo\n- una lista\n| una | tabla |\n# titulo\n"
    assert m.palabras(m.hablado(cuerpo)) == 2


def test_un_tiempo_que_no_suma_ocho_falla():
    ok, evidencia = m.secciones_y_tiempo(
        TEXTO.replace("## 2. Arquitectura (2 min)",
                      "## 2. Arquitectura (3 min)")
    )
    assert not ok
    assert "9" in evidencia
    ok, evidencia = m.secciones_y_tiempo(
        TEXTO.replace("## 2. Arquitectura (2 min)",
                      "## 2. Arquitectura (1 min)")
    )
    assert not ok
    assert "suman 7 min" in evidencia


def test_una_seccion_ausente_o_en_otro_orden_falla():
    sin_cierre = TEXTO.split("## 5. Cierre")[0]
    ok, evidencia = m.secciones_y_tiempo(sin_cierre)
    assert not ok
    assert evidencia == "faltan las secciones: cierre"
    cambiado = TEXTO.replace("## 1. Problema (1 min)", "## 1. Cierre (1 min)")
    cambiado = cambiado.replace("## 5. Cierre (1 min)",
                                "## 5. Problema (1 min)")
    ok, evidencia = m.secciones_y_tiempo(cambiado)
    assert not ok
    assert "orden" in evidencia


def test_un_identificador_que_no_existe_falla():
    ok, evidencia = m.identificadores(TEXTO + "\nVer D-99.\n")
    assert not ok
    assert "D-99 no existe" in evidencia


def test_un_numero_de_pedido_no_se_confunde_con_un_identificador():
    assert m.citados("el pedido PED-1001 y el aviso CVE-2099") == set()
    assert m.citados("D-01, LIM-02 y R-06") == {"D-01", "LIM-02", "R-06"}


def test_la_parte_de_riesgos_sin_riesgos_ni_limitaciones_falla():
    sin_ids = re.sub(r"\((?:LIM|R|D)-\d{2}[^)]*\)", "", TEXTO)
    sin_ids = re.sub(r"\b(?:R|LIM)-\d{2}\b", "algo", sin_ids)
    ok, evidencia = m.identificadores(sin_ids)
    assert not ok
    assert "riesgos no cita ningun R-" in evidencia
    assert "riesgos no cita ningun LIM-" in evidencia


def test_la_arquitectura_sin_decisiones_falla():
    arquitectura = m.cuerpo_de(TEXTO, "arquitectura")
    sin_d = TEXTO.replace(arquitectura, re.sub(r"D-\d{2}", "una decision",
                                              arquitectura))
    ok, evidencia = m.identificadores(sin_d)
    assert not ok
    assert "arquitectura no cita ningun D-" in evidencia


def test_nombrar_otro_riesgo_en_lugar_de_r06_falla():
    riesgos = m.cuerpo_de(TEXTO, "riesgos")
    ok, evidencia = m.riesgos_mayores(
        TEXTO.replace(riesgos, riesgos.replace("R-06", "R-02"))
    )
    assert not ok
    assert "R-06" in evidencia
    assert "R-01" not in evidencia


def test_los_riesgos_mayores_salen_de_la_matriz_y_no_de_una_lista():
    mayor = max(m.riesgos.residual(r) for r in m.riesgos.RIESGOS)
    debidos = {r["id"] for r in m.riesgos.RIESGOS
               if m.riesgos.residual(r) == mayor}
    assert debidos == {"R-01", "R-06"}
    assert debidos <= m.citados(m.cuerpo_de(TEXTO, "riesgos"))


def test_una_cifra_vieja_falla(monkeypatch):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE + 1)
    ok, evidencia = m.cifras(TEXTO)
    assert not ok
    assert f"dice {DICE} pruebas y hay {DICE + 1}" in evidencia


def test_las_cifras_vigentes_pasan(monkeypatch):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE)
    ok, evidencia = m.cifras(TEXTO)
    assert ok, evidencia


def test_un_guion_sin_cifras_no_pasa_en_vacio():
    ok, _ = m.cifras("Un guion sin numeros.")
    assert not ok


def test_una_cifra_de_riesgos_o_de_limitaciones_equivocada_falla(
    monkeypatch,
):
    def boom():
        raise AssertionError("no debe ejecutar la suite sin cifra de pruebas")

    monkeypatch.setattr(m, "pruebas_que_pasan", boom)
    ok, evidencia = m.cifras("La matriz tiene 11 riesgos y 4 limitaciones.")
    assert not ok
    assert "dice 11 riesgos y hay 10" in evidencia
    assert "dice 4 limitaciones y hay 6" in evidencia
    ok, _ = m.cifras("La matriz tiene 10 riesgos y 6 limitaciones.")
    assert ok


def test_el_numero_al_final_de_una_linea_y_el_sustantivo_en_la_siguiente(
    monkeypatch,
):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: 7)
    ok, _ = m.cifras("Hay 7\npruebas automaticas.")
    assert ok


def test_la_cifra_de_ejemplos_sale_de_ejemplos_api(monkeypatch):
    monkeypatch.setattr(m, "EJEMPLOS", [{}, {}, {}])
    ok, evidencia = m.cifras("Se generan 7 ejemplos.")
    assert not ok
    assert "dice 7 ejemplos y hay 3" in evidencia
    assert m.cifras("Se generan 3 ejemplos.")[0]


def test_las_pruebas_que_pasan_leen_el_conteo_de_pytest(monkeypatch):
    class Salida:
        stdout = "3 failed, 120 passed, 2 skipped in 1.00s\n"

    capturado = {}

    def falso(orden, **kw):
        capturado["orden"] = orden
        capturado["env"] = kw["env"]
        return Salida()

    monkeypatch.setenv("DOCKER_BIN", "/bin/false")
    monkeypatch.setattr(m.subprocess, "run", falso)
    assert m.pruebas_que_pasan() == 120
    assert capturado["orden"][1:] == ["-m", "pytest", "-q"]
    assert "DOCKER_BIN" not in capturado["env"]
    Salida.stdout = "sin conteo"
    assert m.pruebas_que_pasan() == 0


def preparar_proyecto(tmp_path, monkeypatch, archivos):
    for nombre, contenido in archivos.items():
        ruta = tmp_path / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8")
    monkeypatch.chdir(tmp_path)


def test_una_tecnologia_que_no_esta_en_el_codigo_falla(
    tmp_path, monkeypatch,
):
    preparar_proyecto(tmp_path, monkeypatch, {"app.py": "import fastapi\n"})
    ok, evidencia = m.tecnologias("Usamos FastAPI y Redis.")
    assert not ok
    assert evidencia.startswith("Redis no aparece")


def test_las_tecnologias_presentes_pasan(tmp_path, monkeypatch):
    preparar_proyecto(
        tmp_path, monkeypatch,
        {"app.py": "import fastapi\n", "compose.yaml": "# Docker compose\n"},
    )
    ok, evidencia = m.tecnologias("FastAPI con Docker.")
    assert ok, evidencia


def test_un_guion_sin_tecnologias_no_pasa_en_vacio(tmp_path, monkeypatch):
    preparar_proyecto(tmp_path, monkeypatch, {"app.py": "x = 1\n"})
    assert not m.tecnologias("Un guion sin nombres propios.")[0]


def test_un_comentario_en_un_archivo_oculto_no_cuenta(tmp_path, monkeypatch):
    preparar_proyecto(
        tmp_path, monkeypatch,
        {"app.py": "x = 1\n", ".gitignore": "# Redis\n"},
    )
    assert not m.tecnologias("Usamos Redis.")[0]


def test_una_palabra_mas_larga_no_satisface_a_la_tecnologia(
    tmp_path, monkeypatch,
):
    preparar_proyecto(
        tmp_path, monkeypatch, {"Dockerfile": "# Dockerfile de prueba\n"}
    )
    assert not m.tecnologias("Usamos Docker.")[0]


def test_una_palabra_mas_larga_en_el_guion_no_cuenta_como_la_tecnologia(
    tmp_path, monkeypatch,
):
    preparar_proyecto(tmp_path, monkeypatch, {"app.py": "import fastapi\n"})
    ok, evidencia = m.tecnologias("Usamos FastAPI y un Dockerfile.")
    assert ok, evidencia
    assert "Docker" not in evidencia


def test_las_pruebas_no_cuentan_como_codigo(tmp_path, monkeypatch):
    preparar_proyecto(
        tmp_path, monkeypatch,
        {"app.py": "x = 1\n", "test/unit/test_x.py": "# Redis\n"},
    )
    assert not m.tecnologias("Usamos Redis.")[0]


def test_una_diapositiva_de_mas_falla():
    filas = "".join(f"| {i} | Cierre | algo |\n" for i in range(7, 10))
    ok, evidencia = m.diapositivas(TEXTO.rstrip("\n") + "\n" + filas)
    assert not ok
    assert "9 diapositivas y el maximo es 8" in evidencia


def test_ocho_diapositivas_justo_en_el_tope_pasan():
    filas = "".join(f"| {i} | Cierre | algo |\n" for i in range(7, 9))
    ok, evidencia = m.diapositivas(TEXTO.rstrip("\n") + "\n" + filas)
    assert ok, evidencia


def test_una_parte_sin_diapositiva_o_sin_tabla_falla():
    sin_demo = "\n".join(
        l for l in TEXTO.splitlines() if "| Demo |" not in l
    )
    ok, evidencia = m.diapositivas(sin_demo)
    assert not ok
    assert "demo" in evidencia
    assert not m.diapositivas("## Diapositivas\nsin tabla\n")[0]
    assert not m.diapositivas("sin la seccion")[0]


def test_un_paso_que_no_coincide_con_la_demo_falla():
    ok, evidencia = m.demo_coincide(
        TEXTO.replace("PASO-3 Una pregunta fuera del manual",
                      "PASO-3 Otra cosa")
    )
    assert not ok
    assert "PASO-3" in evidencia


def test_un_paso_de_menos_o_ninguno_falla():
    ok, evidencia = m.demo_coincide(
        sin_linea(TEXTO, "- PASO-7 Una falla honesta sin claves\n")
    )
    assert not ok
    assert "lista 6 pasos y la demo tiene 7" in evidencia
    ok, evidencia = m.demo_coincide("## 4. Demo (2 min)\n- sin ids\n")
    assert not ok
    assert "no lista pasos PASO-n" in evidencia


def test_un_identificador_de_paso_distinto_con_el_mismo_titulo_falla():
    ok, evidencia = m.demo_coincide(
        TEXTO.replace("PASO-3 Una pregunta fuera del manual",
                      "PASO-9 Una pregunta fuera del manual")
    )
    assert not ok
    assert "PASO-9" in evidencia


def test_los_titulos_se_comparan_sin_tildes_ni_mayusculas():
    ok, evidencia = m.demo_coincide(
        TEXTO.replace("Una limitaci\xf3n a la vista",
                      "UNA LIMITACION A LA VISTA")
    )
    assert ok, evidencia


def test_una_marca_de_pendiente_falla_pero_la_palabra_todo_no():
    assert not m.pendientes_y_secretos(TEXTO + "\n[COMPLETAR] algo\n")[0]
    assert not m.pendientes_y_secretos(TEXTO + "\n[completar] algo\n")[0]
    assert not m.pendientes_y_secretos(TEXTO + "\nTODO revisar\n")[0]
    assert m.pendientes_y_secretos(TEXTO + "\nlo vimos todo\n")[0]


def test_una_clave_de_ejemplo_falla_sin_mostrar_su_valor():
    linea = "GEMINI" + "_API_KEY=" + "q" * 14
    ok, evidencia = m.pendientes_y_secretos(TEXTO + "\n" + linea + "\n")
    assert not ok
    assert "valor de secreto" in evidencia
    assert "q" * 14 not in evidencia


def test_ids_existentes_lee_el_proyecto_y_no_una_lista_propia():
    existen = m.ids_existentes()
    assert existen["D"] == {f"D-0{i}" for i in range(1, 8)}
    assert {"R-01", "R-06"} <= existen["R"]
    assert "LIM-05" in existen["LIM"]


def test_main_sin_guion_devuelve_uno(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(m, "GUION", tmp_path / "no_existe.md")
    assert m.main() == 1
    assert "no existe" in capsys.readouterr().out


def test_main_cumple_nueve_reglas_y_devuelve_cero(monkeypatch, capsys):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE)
    assert m.main() == 0
    salida = capsys.readouterr().out
    assert "9 de 9 comprobaciones cumplidas" in salida
    assert "GUION-9" in salida


def test_main_con_un_guion_roto_devuelve_uno(monkeypatch, tmp_path, capsys):
    roto = tmp_path / "defensa.md"
    roto.write_text(TEXTO + "\n[COMPLETAR]\n", encoding="utf-8")
    monkeypatch.setattr(m, "GUION", roto)
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE)
    assert m.main() == 1
    salida = capsys.readouterr().out
    assert "FALLA GUION-9" in salida
    assert "8 de 9" in salida
