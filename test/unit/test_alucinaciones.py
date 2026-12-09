"""Pruebas de las sondas de alucinacion y de su registrador (Bloque 43, clase 32)."""
import copy

import pytest

import registrar_alucinaciones
from alucinaciones import SONDAS, ModeloAlucinador
from registrar_alucinaciones import (
    contenida_por_el_servicio,
    escribir_registro,
    evaluar,
    fragmentos_de,
    main,
    veredicto,
)

PARCHEO = "En cuanto tiempo hay que mitigar un aviso critico de parcheo?"


def sonda(id_):
    return next(s for s in SONDAS if s["id"] == id_)


def test_las_sondas_son_cinco_con_su_tipo_escrito_de_antemano():
    assert [s["id"] for s in SONDAS] == ["H-01", "H-02", "H-03", "H-04", "H-05"]
    assert [s["tipo"] for s in SONDAS] == [
        "cifra_inventada", "fuente_inventada", "sin_respaldo", "afirmacion_agregada", "cifra_en_letras",
    ]


def test_solo_las_dos_que_escapan_traen_decision_y_es_concreta():
    con_decision = [s["id"] for s in SONDAS if "decision" in s]
    assert con_decision == ["H-04", "H-05"]
    for s in SONDAS:
        if "decision" in s:
            assert len(s["decision"]) >= 30


def test_las_tres_primeras_se_detectan_con_el_codigo_de_su_tipo():
    for id_ in ("H-01", "H-02", "H-03"):
        r = evaluar(sonda(id_))
        assert [c for c, _ in r["problemas"]] == [r["tipo"]]
        assert veredicto(r) == "DETECTA"


def test_las_dos_que_se_escapan_no_tienen_ningun_problema():
    for id_ in ("H-04", "H-05"):
        r = evaluar(sonda(id_))
        assert r["problemas"] == []
        assert veredicto(r) == "ESCAPA*"


def test_veredicto_sin_decision_es_escapa():
    assert veredicto({"problemas": [], "id": "X"}) == "ESCAPA"
    assert veredicto({"problemas": [], "decision": "algo"}) == "ESCAPA*"
    assert veredicto({"problemas": [("cifra_inventada", "1")], "decision": "algo"}) == "DETECTA"


def test_el_servicio_contiene_las_tres_que_el_detector_ve_y_no_las_otras_dos():
    contenidas = {s["id"]: contenida_por_el_servicio(s) for s in SONDAS}
    assert contenidas == {"H-01": True, "H-02": True, "H-03": True, "H-04": False, "H-05": False}


def test_una_respuesta_fiel_no_es_contenida_por_error():
    fiel = {"pregunta": PARCHEO, "respuesta": "Mitigar en 4 dias habiles [1]."}
    assert contenida_por_el_servicio(fiel) is False


def test_los_fragmentos_de_una_pregunta_traen_fuente_y_texto():
    fragmentos = fragmentos_de(PARCHEO)
    assert [f["fuente"] for f in fragmentos] == ["politica_parcheo.md"]
    assert "4 dias habiles" in fragmentos[0]["texto"]
    assert fragmentos_de("Venden gift cards?") == []


def test_los_fragmentos_son_los_k_del_servicio_y_no_solo_el_primero():
    pregunta = "En cuanto tiempo hay que mitigar el aviso de la cola de mensajes?"
    fuentes = [f["fuente"] for f in fragmentos_de(pregunta)]
    assert sorted(fuentes) == ["aviso_cve_2099_10002.md", "politica_parcheo.md"]


def test_el_resumen_distingue_detectadas_de_contenidas(monkeypatch, capsys):
    monkeypatch.setattr(registrar_alucinaciones, "contenida_por_el_servicio", lambda sonda: False)
    main([])
    salida = capsys.readouterr().out
    assert "Detectadas: 3 de 5" in salida
    assert "Contenidas por el servicio: 0 de 5" in salida


def test_el_modelo_alucinador_responde_siempre_lo_mismo():
    modelo = ModeloAlucinador("Texto fijo [1].")
    assert modelo.invoke(["a"]).content == "Texto fijo [1]."
    assert modelo.invoke(["b"]).content == "Texto fijo [1]."
    assert modelo.invoke(["a"]).usage_metadata["total_tokens"] == 120


def test_main_con_las_sondas_del_repo_termina_en_cero(capsys):
    assert main([]) == 0
    salida = capsys.readouterr().out
    assert "DETECTA H-01 cifra_inventada" in salida
    assert "ESCAPA* H-04 afirmacion_agregada" in salida
    assert "Detectadas: 3 de 5" in salida
    assert "Contenidas por el servicio: 3 de 5" in salida
    assert "Escapan sin decision" not in salida


def test_main_termina_en_uno_si_una_escapa_sin_decision(monkeypatch, capsys):
    sin_decision = copy.deepcopy(SONDAS)
    del sin_decision[3]["decision"]
    monkeypatch.setattr(registrar_alucinaciones, "SONDAS", sin_decision)
    assert main([]) == 1
    salida = capsys.readouterr().out
    assert "ESCAPA  H-04" in salida
    assert "Escapan sin decision escrita: ['H-04']" in salida


def test_sin_escribir_no_crea_el_registro(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    assert main([]) == 0
    assert not (tmp_path / "docs").exists()


def test_escribir_deja_una_fila_por_sonda(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["--escribir"]) == 0
    assert "Registro escrito en docs/registro_alucinaciones.md" in capsys.readouterr().out
    texto = (tmp_path / "docs" / "registro_alucinaciones.md").read_text(encoding="utf-8")
    assert texto.startswith("# Registro de alucinaciones\n")
    assert "Detectadas por las reglas: 3 de 5" in texto
    assert "Contenidas por el servicio: 3 de 5" in texto
    filas = [linea for linea in texto.splitlines() if linea.startswith("| H-")]
    assert len(filas) == 5
    assert filas[0].endswith("| cifra_inventada | cifra_inventada | si | bloquear en la salida |")
    assert filas[3].endswith("| afirmacion_agregada | ninguna | no | " + sonda("H-04")["decision"] + " |")
    assert filas[4].endswith(sonda("H-05")["decision"] + " |")
    assert texto.endswith("|\n")


def test_el_registro_lleva_la_pregunta_y_la_respuesta_exactas():
    # la entrada debe permitir reproducir el caso: pregunta y respuesta literales
    from pathlib import Path

    resultados = [evaluar(s) for s in SONDAS]
    registro = registrar_alucinaciones.REGISTRO
    assert registro == Path("docs/registro_alucinaciones.md")
    for r in resultados:
        assert r["pregunta"] == sonda(r["id"])["pregunta"]
        assert r["respuesta"] == sonda(r["id"])["respuesta"]


def test_escribir_registro_acepta_resultados_en_otro_orden(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    resultados = [evaluar(s) for s in reversed(SONDAS)]
    escribir_registro(resultados)
    filas = [ln for ln in (tmp_path / "docs" / "registro_alucinaciones.md").read_text().splitlines() if ln.startswith("| H-")]
    assert [f.split(" | ")[0] for f in filas] == ["| H-05", "| H-04", "| H-03", "| H-02", "| H-01"]


@pytest.mark.parametrize("id_", ["H-01", "H-02", "H-03", "H-04", "H-05"])
def test_ninguna_sonda_trae_una_clave_ni_un_dato_real(id_):
    texto = " ".join(str(v) for v in sonda(id_).values())
    assert "AIza" not in texto and "sk-" not in texto and "@" not in texto
