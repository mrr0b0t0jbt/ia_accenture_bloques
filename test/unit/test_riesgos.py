"""Pruebas de riesgos.py (Bloque 43, clase 32): puntaje, categoria, orden, huella, registro y forma de la matriz."""
import copy
import re

import pytest

import riesgos
from alucinaciones import SONDAS
from ataques import ATAQUES

TIPOS = ("ataques", "fuga", "alucinacion", "matriz", "pruebas", "comando")


@pytest.fixture
def registro(tmp_path, monkeypatch):
    ruta = tmp_path / "docs" / "matriz_riesgos.md"
    monkeypatch.setattr(riesgos, "REGISTRO", ruta)
    return ruta


@pytest.mark.parametrize(
    "valor, esperada",
    [(1, "BAJO"), (3, "BAJO"), (4, "MEDIO"), (8, "MEDIO"), (9, "ALTO"), (14, "ALTO"), (15, "CRITICO"), (25, "CRITICO")],
)
def test_las_categorias_cortan_en_4_9_y_15(valor, esperada):
    assert riesgos.categoria(valor) == esperada


def test_el_puntaje_es_probabilidad_por_impacto():
    assert riesgos.puntaje(4, 4) == 16 and riesgos.puntaje(2, 5) == 10 and riesgos.puntaje(1, 1) == 1


def test_inherente_y_residual_usan_sus_propios_valores():
    r = {"probabilidad": 4, "impacto": 4, "residual": {"probabilidad": 3, "impacto": 4}}
    assert riesgos.inherente(r) == 16 and riesgos.residual(r) == 12


def test_cifra_junta_el_valor_y_la_categoria():
    assert riesgos.cifra(16) == "16 CRITICO" and riesgos.cifra(3) == "3 BAJO"


def test_los_estados_son_tres():
    assert riesgos.ESTADOS == ("verificada", "parcial", "aceptada")


def test_la_matriz_tiene_diez_riesgos_con_ids_unicos_y_consecutivos():
    ids = [r["id"] for r in riesgos.RIESGOS]
    assert ids == [f"R-{n:02d}" for n in range(1, 11)]


def test_cada_riesgo_trae_los_ocho_campos_y_valores_de_1_a_5():
    for r in riesgos.RIESGOS:
        for campo in ("id", "riesgo", "probabilidad", "impacto", "mitigacion", "evidencia", "estado", "residual"):
            assert campo in r, (r["id"], campo)
        for valor in (r["probabilidad"], r["impacto"], *r["residual"].values()):
            assert isinstance(valor, int) and 1 <= valor <= 5


def test_cada_evidencia_tiene_un_tipo_conocido_y_un_nombre():
    for r in riesgos.RIESGOS:
        for ref in r["evidencia"]:
            tipo, _, nombre = ref.partition(":")
            assert tipo in TIPOS and nombre, ref


def test_las_evidencias_de_ataques_y_sondas_existen():
    ataques = {a["id"] for a in ATAQUES}
    sondas = {s["id"] for s in SONDAS}
    for r in riesgos.RIESGOS:
        for ref in r["evidencia"]:
            tipo, _, nombre = ref.partition(":")
            if tipo == "ataques":
                assert nombre in ataques, ref
            if tipo == "alucinacion":
                assert nombre in sondas, ref


def test_los_ataques_apuntan_a_riesgos_que_existen():
    ids = {r["id"] for r in riesgos.RIESGOS}
    for a in ATAQUES:
        assert set(a["cubre"]) <= ids, a["id"]


def test_los_riesgos_parciales_y_aceptados_declaran_limites_y_nota():
    for r in riesgos.RIESGOS:
        if r["estado"] in ("parcial", "aceptada"):
            assert r["limites"] and len(r["nota"]) >= 20, r["id"]


def test_el_riesgo_aceptado_no_baja_y_los_otros_si():
    for r in riesgos.RIESGOS:
        if r["estado"] == "aceptada":
            assert riesgos.residual(r) == riesgos.inherente(r)
        else:
            assert riesgos.residual(r) < riesgos.inherente(r), r["id"]


def test_el_orden_va_de_mayor_a_menor_riesgo_que_queda_y_lo_parcial_encabeza():
    orden = riesgos.ordenados()
    residuales = [riesgos.residual(r) for r in orden]
    assert residuales == sorted(residuales, reverse=True)
    assert [r["id"] for r in orden[:3]] == ["R-01", "R-06", "R-09"]
    assert [r["id"] for r in orden[3:]] == ["R-03", "R-04", "R-07", "R-05", "R-10", "R-02", "R-08"]


def test_la_huella_son_12_hex_y_no_cambia_entre_llamadas():
    assert re.fullmatch(r"[0-9a-f]{12}", riesgos.huella())
    assert riesgos.huella() == riesgos.huella()


def test_la_huella_cambia_con_cualquier_valor_de_un_riesgo(monkeypatch):
    original = riesgos.huella()
    for cambio in (("probabilidad", 5), ("estado", "parcial"), ("mitigacion", "otra")):
        copia = copy.deepcopy(riesgos.RIESGOS)
        copia[1][cambio[0]] = cambio[1]
        monkeypatch.setattr(riesgos, "RIESGOS", copia)
        assert riesgos.huella() != original, cambio


def test_la_huella_no_depende_del_orden_de_las_claves(monkeypatch):
    original = riesgos.huella()
    invertida = [dict(reversed(list(r.items()))) for r in riesgos.RIESGOS]
    assert [list(r) for r in invertida] != [list(r) for r in riesgos.RIESGOS]
    monkeypatch.setattr(riesgos, "RIESGOS", invertida)
    assert riesgos.huella() == original


def test_el_registro_lleva_huella_cantidad_y_una_fila_por_riesgo_en_orden(registro):
    riesgos.escribir_registro()
    texto = registro.read_text(encoding="utf-8")
    assert f"Huella de la matriz: {riesgos.huella()}" in texto
    assert "Riesgos: 10" in texto
    filas = [linea for linea in texto.splitlines() if linea.startswith("| R-")]
    assert [f.split(" | ")[0] for f in filas] == [f"| {r['id']}" for r in riesgos.ordenados()]
    assert "16 CRITICO" in filas[0] and "12 ALTO" in filas[0]
    assert texto.endswith("|\n") and "\r" not in texto


def test_el_registro_muestra_la_supervision_o_la_nota(registro):
    riesgos.escribir_registro()
    texto = registro.read_text(encoding="utf-8")
    assert "Persona revisa 20 respuestas por semana contra el manual" in texto
    assert "El indice simulado no normaliza la tilde suelta" in texto


def test_el_registro_crea_la_carpeta_si_falta(registro):
    assert not registro.parent.exists()
    riesgos.escribir_registro()
    assert registro.exists()


def test_main_imprime_el_ranking_y_no_escribe_sin_la_opcion(registro, capsys):
    assert riesgos.main([]) == 0
    salida = capsys.readouterr().out
    assert salida.splitlines()[0].startswith("R-01 CRITICO  -> ALTO     parcial")
    assert "R-09 MEDIO    -> MEDIO    aceptada" in salida
    assert not registro.exists()


def test_main_con_escribir_deja_el_registro_y_lo_dice(registro, capsys):
    assert riesgos.main(["--escribir"]) == 0
    assert registro.exists()
    assert "Registro escrito en" in capsys.readouterr().out
