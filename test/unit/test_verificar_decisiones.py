"""Pruebas de verificar_decisiones.py (Bloque 45, parte C): cada regla pasa con los documentos sanos y falla con su defecto.

Los documentos de docs/ son los reales; el README de cada prueba es uno temporal, para que las pruebas no dependan de
la redaccion del README del repositorio.
"""
from pathlib import Path

import pytest

import riesgos
import transferencia
import verificar_decisiones as v

RAIZ = Path(__file__).resolve().parents[2]
DECISIONES_REALES = ("D-01", "D-02", "D-03", "D-04", "D-05", "D-06", "D-07")
ORIGENES_REALES = {
    "alucinaciones:H-04", "alucinaciones:H-05", "ataques:A-08", "matriz_pruebas:MP-04", "matriz_pruebas:MP-01",
    "matriz_pruebas:MP-07",
}


@pytest.fixture(autouse=True)
def documentos_reales(monkeypatch):
    monkeypatch.setattr(v, "DECISIONES", RAIZ / "docs" / "decisiones.md")
    monkeypatch.setattr(v, "LIMITACIONES", RAIZ / "docs" / "limitaciones.md")


@pytest.fixture
def readme_sano(tmp_path, monkeypatch):
    """Un README que cita las siete decisiones, las seis limitaciones y enlaza los dos documentos."""
    lineas = ["# Proyecto", "Detalle en docs/decisiones.md y docs/limitaciones.md."]
    lineas += [f"- Decision ({i})." for i in DECISIONES_REALES]
    lineas += [f"- {i}. Limitacion." for i in ("LIM-01", "LIM-02", "LIM-03", "LIM-04", "LIM-05", "LIM-06")]
    ruta = tmp_path / "README.md"
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    monkeypatch.setattr(v, "README", ruta)
    return ruta


def decision(**cambios):
    campos = {
        "Estado": "vigente",
        "Contexto": "x",
        "Decisión": "x",
        "Alternativas descartadas": "una alternativa que se descarto por una razon concreta",
        "Costo": "un costo que se acepta y que alguien puede cuestionar",
    }
    campos.update(cambios)
    return campos


def cinco(**cambios):
    return {f"D-0{i}": decision(**cambios) for i in range(1, 6)}


def test_las_decisiones_se_leen_con_sus_campos():
    decisiones = v.leer_decisiones()
    assert tuple(decisiones) == DECISIONES_REALES
    assert decisiones["D-01"]["Estado"] == "vigente"
    assert "Sonnet" in decisiones["D-01"]["Decisión"]
    assert "LIM-01" in decisiones["D-02"]["Costo"]


def test_una_linea_de_continuacion_se_une_al_campo(tmp_path, monkeypatch):
    ruta = tmp_path / "decisiones.md"
    ruta.write_text(
        "## D-01 Una\n\n- **Estado:** vigente\n- **Costo:** primera linea\n  segunda linea\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(v, "DECISIONES", ruta)
    assert v.leer_decisiones()["D-01"]["Costo"] == "primera linea segunda linea"


def test_las_limitaciones_se_leen_de_la_tabla():
    filas = v.leer_limitaciones()
    assert tuple(filas) == ("LIM-01", "LIM-02", "LIM-03", "LIM-04", "LIM-05", "LIM-06")
    assert filas["LIM-01"]["riesgo"] == "R-09"
    assert filas["LIM-01"]["origen"] == "matriz_pruebas:MP-04"
    assert filas["LIM-04"]["riesgo"] == "R-06"


def test_una_fila_con_una_barra_de_mas_no_se_lee(tmp_path, monkeypatch):
    ruta = tmp_path / "limitaciones.md"
    ruta.write_text(
        "| ID | Que | Origen | Riesgo | Efecto | Decision |\n|---|---|---|---|---|---|\n"
        "| LIM-01 | a | b | R-09 | c | d |\n"
        "| LIM-02 | a | con | barra | b | R-09 | c | d |\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(v, "LIMITACIONES", ruta)
    assert list(v.leer_limitaciones()) == ["LIM-01"]


def test_el_codigo_declara_las_seis_limitaciones_y_lo_que_halle_la_prueba():
    extra = v.declaradas() - ORIGENES_REALES
    assert ORIGENES_REALES <= v.declaradas()
    assert all(origen.startswith("transferencia:") for origen in extra)


def test_los_documentos_reales_pasan_las_reglas_que_no_miran_el_readme():
    decisiones = v.leer_decisiones()
    filas = v.leer_limitaciones()
    for ok, evidencia in (
        v.decisiones_completas(decisiones),
        v.costos_reales(decisiones),
        v.limitaciones_completas(filas),
        v.limitaciones_utiles(filas),
        v.transferencia_registrada(filas),
    ):
        assert ok, evidencia


def test_una_decision_sin_costo_no_pasa():
    decisiones = cinco()
    decisiones["D-03"].pop("Costo")
    ok, evidencia = v.decisiones_completas(decisiones)
    assert not ok
    assert "D-03" in evidencia and "Costo" in evidencia


def test_menos_de_cinco_decisiones_no_pasa():
    ok, evidencia = v.decisiones_completas({f"D-0{i}": decision() for i in range(1, 5)})
    assert not ok
    assert "hay 4, se piden 5" in evidencia


def test_un_estado_desconocido_no_pasa_y_reemplazada_si():
    ok, evidencia = v.decisiones_completas({**cinco(), "D-06": decision(Estado="borrador")})
    assert not ok
    assert "D-06" in evidencia and "borrador" in evidencia
    ok, _ = v.decisiones_completas({**cinco(), "D-06": decision(Estado="reemplazada")})
    assert ok


@pytest.mark.parametrize("campo", ["Alternativas descartadas", "Costo"])
def test_un_campo_que_dice_solo_ninguna_no_pasa(campo):
    decisiones = cinco()
    decisiones["D-02"][campo] = "Ninguna."
    ok, evidencia = v.costos_reales(decisiones)
    assert not ok
    assert f"D-02: {campo} demasiado corto" in evidencia


def test_el_readme_sano_cita_las_decisiones_y_enlaza_los_documentos(readme_sano):
    ok, evidencia = v.readme_cita(v.leer_decisiones())
    assert ok, evidencia
    assert "7 decisiones" in evidencia


def test_una_decision_que_el_readme_dejo_de_citar_se_nombra(readme_sano):
    readme_sano.write_text(readme_sano.read_text(encoding="utf-8").replace("(D-04)", "(cuatro)"), encoding="utf-8")
    ok, evidencia = v.readme_cita(v.leer_decisiones())
    assert not ok
    assert "el README no cita D-04" in evidencia


def test_el_readme_que_cita_una_decision_inexistente_se_nombra(readme_sano):
    readme_sano.write_text(readme_sano.read_text(encoding="utf-8") + "- Otra (D-42).\n", encoding="utf-8")
    ok, evidencia = v.readme_cita(v.leer_decisiones())
    assert not ok
    assert "el README cita D-42 y no existe" in evidencia


def test_el_readme_sin_el_enlace_a_un_documento_se_nombra(readme_sano):
    readme_sano.write_text(
        readme_sano.read_text(encoding="utf-8").replace("docs/limitaciones.md", "limitaciones"), encoding="utf-8"
    )
    ok, evidencia = v.readme_cita(v.leer_decisiones())
    assert not ok
    assert "el README no enlaza docs/limitaciones.md" in evidencia


def test_una_decision_reemplazada_no_exige_cita(readme_sano):
    decisiones = v.leer_decisiones()
    decisiones["D-01"]["Estado"] = "reemplazada"
    readme_sano.write_text(readme_sano.read_text(encoding="utf-8").replace("(D-01)", "(uno)"), encoding="utf-8")
    ok, evidencia = v.readme_cita(decisiones)
    assert ok, evidencia


def test_un_id_dentro_de_otra_palabra_no_cuenta_como_decision():
    assert v.ID_D.findall("Aviso PED-1001 y D-03, no D-100.") == ["D-03"]


def test_toda_limitacion_declarada_esta_registrada():
    ok, evidencia = v.limitaciones_completas(v.leer_limitaciones())
    assert ok, evidencia
    assert "6 origenes declarados" in evidencia


def test_una_limitacion_declarada_y_no_registrada_se_nombra():
    filas = v.leer_limitaciones()
    filas.pop("LIM-02")
    ok, evidencia = v.limitaciones_completas(filas)
    assert not ok
    assert "ataques:A-08 se declara y no esta registrada" in evidencia


def test_una_limitacion_registrada_y_no_declarada_se_nombra():
    filas = v.leer_limitaciones()
    filas["LIM-02"]["origen"] += ", ataques:A-99"
    ok, evidencia = v.limitaciones_completas(filas)
    assert not ok
    assert "ataques:A-99 esta registrada y no se declara" in evidencia


def test_una_limitacion_nueva_en_el_codigo_se_nombra(monkeypatch):
    monkeypatch.setattr(v, "declaradas", lambda: ORIGENES_REALES | {"matriz_pruebas:MP-99"})
    ok, evidencia = v.limitaciones_completas(v.leer_limitaciones())
    assert not ok
    assert "matriz_pruebas:MP-99 se declara y no esta registrada" in evidencia


def test_una_fila_con_dos_origenes_registra_los_dos():
    filas = v.leer_limitaciones()
    filas["LIM-01"]["origen"] = "matriz_pruebas:MP-04, ataques:A-08"
    filas.pop("LIM-02")
    ok, evidencia = v.limitaciones_completas(filas)
    assert ok, evidencia


def test_el_riesgo_debe_listar_cada_origen_de_una_fila_con_dos(monkeypatch):
    filas = v.leer_limitaciones()
    filas["LIM-01"]["origen"] = "matriz_pruebas:MP-04, ataques:A-08"
    solo_a08 = [dict(r, limites=["A-08"]) if r["id"] == "R-09" else r for r in riesgos.RIESGOS]
    monkeypatch.setattr(riesgos, "RIESGOS", solo_a08)
    ok, evidencia = v.limitaciones_utiles(filas)
    assert not ok
    assert "LIM-01: R-09 no lista MP-04" in evidencia
    assert "no lista A-08" not in evidencia


def test_un_riesgo_que_no_existe_no_pasa():
    filas = v.leer_limitaciones()
    filas["LIM-03"]["riesgo"] = "R-99"
    ok, evidencia = v.limitaciones_utiles(filas)
    assert not ok
    assert "LIM-03: el riesgo R-99 no existe" in evidencia


def test_un_riesgo_verificado_no_cubre_una_limitacion():
    filas = v.leer_limitaciones()
    verificado = next(r["id"] for r in riesgos.RIESGOS if r["estado"] == "verificada")
    filas["LIM-03"]["riesgo"] = verificado
    ok, evidencia = v.limitaciones_utiles(filas)
    assert not ok
    assert f"LIM-03: {verificado} esta verificada" in evidencia


@pytest.mark.parametrize("columna", ["efecto", "decision"])
def test_una_limitacion_sin_efecto_o_sin_decision_no_pasa(columna):
    filas = v.leer_limitaciones()
    filas["LIM-04"][columna] = "Nada."
    ok, evidencia = v.limitaciones_utiles(filas)
    assert not ok
    assert f"LIM-04: {columna} demasiado corto" in evidencia


def test_el_riesgo_debe_listar_los_origenes_de_la_limitacion(monkeypatch):
    sin_limite = [dict(r, limites=[]) if r["id"] == "R-09" else r for r in riesgos.RIESGOS]
    monkeypatch.setattr(riesgos, "RIESGOS", sin_limite)
    ok, evidencia = v.limitaciones_utiles(v.leer_limitaciones())
    assert not ok
    assert "LIM-01: R-09 no lista MP-04" in evidencia


def test_el_readme_sano_lista_las_limitaciones(readme_sano):
    ok, evidencia = v.readme_limitaciones(v.leer_limitaciones())
    assert ok, evidencia
    assert "las 6 limitaciones" in evidencia


def test_una_limitacion_que_el_readme_dejo_de_listar_se_nombra(readme_sano):
    readme_sano.write_text(readme_sano.read_text(encoding="utf-8").replace("LIM-04", "LIM"), encoding="utf-8")
    ok, evidencia = v.readme_limitaciones(v.leer_limitaciones())
    assert not ok
    assert "el README no menciona LIM-04" in evidencia


def test_main_con_todo_sano_imprime_siete_de_siete_y_sale_con_cero(readme_sano, capsys):
    assert v.main() == 0
    salida = capsys.readouterr().out
    assert "7 de 7 comprobaciones cumplidas" in salida
    assert "PASA  DEC-7" in salida
    assert "FALLA" not in salida


def test_main_con_un_readme_incompleto_sale_con_uno_y_nombra_la_regla(readme_sano, capsys):
    readme_sano.write_text("# Proyecto sin nada\n", encoding="utf-8")
    assert v.main() == 1
    salida = capsys.readouterr().out
    assert "FALLA DEC-3" in salida and "FALLA DEC-6" in salida
    assert "PASA  DEC-1" in salida
    assert "5 de 7 comprobaciones cumplidas" in salida


# --- DEC-7: lo que halla la prueba de transferencia (datos de ejemplo, no una prueba real) ---


def observacion(**cambios):
    base = {
        "id": "T-05", "pasada": 1, "momento": "hacer preguntas", "que_paso": "ejemplo",
        "pregunto": False, "causa": "producto", "arreglo": "ejemplo", "ref": "LIM-01",
        "estado": "declarada",
    }
    base.update(cambios)
    return base


def test_una_observacion_del_producto_se_declara_como_origen(monkeypatch):
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [observacion(), observacion(id="T-06", causa="documentacion")])
    assert "transferencia:T-05" in v.declaradas()
    assert "transferencia:T-06" not in v.declaradas()


def test_sin_observaciones_la_regla_de_transferencia_pasa(monkeypatch):
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [])
    ok, evidencia = v.transferencia_registrada(v.leer_limitaciones())
    assert ok, evidencia


def test_una_observacion_del_producto_cuya_limitacion_no_existe_se_nombra(monkeypatch):
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [observacion(ref="LIM-42")])
    ok, evidencia = v.transferencia_registrada(v.leer_limitaciones())
    assert not ok
    assert "T-05: LIM-42 no existe" in evidencia


def test_una_observacion_sin_ref_se_nombra(monkeypatch):
    sin_ref = observacion()
    sin_ref.pop("ref")
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [sin_ref])
    ok, evidencia = v.transferencia_registrada(v.leer_limitaciones())
    assert not ok
    assert "T-05: None no existe" in evidencia


def test_una_limitacion_que_no_cita_la_observacion_se_nombra(monkeypatch):
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [observacion()])
    ok, evidencia = v.transferencia_registrada(v.leer_limitaciones())
    assert not ok
    assert "LIM-01 no cita T-05" in evidencia


def test_una_limitacion_que_cita_la_observacion_pasa(monkeypatch):
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [observacion()])
    filas = v.leer_limitaciones()
    filas["LIM-01"]["origen"] += ", transferencia:T-05"
    ok, evidencia = v.transferencia_registrada(filas)
    assert ok, evidencia


def test_una_observacion_del_producto_sin_fila_registrada_rompe_dec_4(monkeypatch):
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [observacion()])
    ok, evidencia = v.limitaciones_completas(v.leer_limitaciones())
    assert not ok
    assert "transferencia:T-05 se declara y no esta registrada" in evidencia


def test_una_observacion_que_no_es_del_producto_no_necesita_limitacion(monkeypatch):
    sin_ref = observacion(causa="documentacion", id="T-01")
    sin_ref.pop("ref")
    monkeypatch.setattr(transferencia, "OBSERVACIONES", [sin_ref])
    ok, evidencia = v.transferencia_registrada(v.leer_limitaciones())
    assert ok, evidencia
