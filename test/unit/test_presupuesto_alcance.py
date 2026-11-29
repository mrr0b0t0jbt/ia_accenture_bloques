import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent.parent
SCRIPT = RAIZ / "scripts" / "presupuesto_alcance.py"

_spec = importlib.util.spec_from_file_location("script_presupuesto_alcance", SCRIPT)
pa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pa)


def _f(id_, horas, capa, tipo, novedad, sistema_real=False):
    return {"id": id_, "horas": horas, "capa": capa, "nombre": f"funcionalidad {id_}", "tipo": tipo,
            "novedad": novedad, "sistema_real": sistema_real}


# Lista de la leccion "Como acotar un proyecto ambicioso" (ejercicio aparte, 71 horas pedidas).
LISTA_CLASE = [
    _f("RF-01", 2, "api", "imprescindible", True),
    _f("RF-02", 2, "rag", "imprescindible", False),
    _f("RF-03", 2, "contenedor", "imprescindible", True),
    _f("RF-04", 10, "otra", "imprescindible", True, True),
    _f("RF-05", 2, "otra", "deseable", False),
    _f("RF-06", 3, "otra", "deseable", False),
    _f("RF-07", 8, "otra", "deseable", True, True),
    _f("RF-08", 12, "otra", "deseable", True),
    _f("RF-09", 6, "otra", "deseable", True),
    _f("RF-10", 4, "otra", "deseable", False),
]


@pytest.fixture
def horas(monkeypatch):
    def fijar(valor):
        monkeypatch.setattr(pa, "HORAS_DISPONIBLES", valor)
    return fijar


def test_horas_reales_aplica_el_factor_solo_con_novedad():
    assert pa.horas_reales(_f("X", 2, "api", "imprescindible", True)) == 3.0
    assert pa.horas_reales(_f("X", 2, "api", "imprescindible", False)) == 2


@pytest.mark.parametrize("disponibles, neto", [(20, 10.0), (15, 7.5), (30, 15.0)])
def test_presupuesto_neto(horas, disponibles, neto):
    horas(disponibles)
    assert pa.presupuesto() == neto


def test_el_presupuesto_redondea_para_evitar_error_de_coma_flotante(horas):
    horas(33)
    assert pa.presupuesto() == 16.5


def test_recortar_con_la_lista_de_la_clase_y_20_horas(horas):
    horas(20)
    dentro, fuera, usado = pa.recortar(LISTA_CLASE)
    assert [f["id"] for f in dentro] == ["RF-02", "RF-01", "RF-03", "RF-05"]
    assert usado == 10.0
    assert {f["id"]: motivo for f, motivo in fuera} == {
        "RF-04": "requiere datos o sistemas reales", "RF-07": "requiere datos o sistemas reales",
        "RF-06": "no cabe en el presupuesto", "RF-10": "no cabe en el presupuesto",
        "RF-09": "no cabe en el presupuesto", "RF-08": "no cabe en el presupuesto"}


def test_informe_de_la_clase_con_20_horas(horas, capsys):
    horas(20)
    pa.informe(LISTA_CLASE)
    assert capsys.readouterr().out.split("\n") == [
        "Pedido: 71.0 h | Presupuesto: 10.0 h (7.1 veces lo disponible)",
        "",
        "DENTRO DEL MVP (10.0 h):",
        "  RF-02 funcionalidad RF-02 [rag, 2.0 h]",
        "  RF-01 funcionalidad RF-01 [api, 3.0 h]",
        "  RF-03 funcionalidad RF-03 [contenedor, 3.0 h]",
        "  RF-05 funcionalidad RF-05 [otra, 2.0 h]",
        "",
        "FUERA DE ALCANCE:",
        "  RF-04 funcionalidad RF-04 -> requiere datos o sistemas reales",
        "  RF-06 funcionalidad RF-06 -> no cabe en el presupuesto",
        "  RF-10 funcionalidad RF-10 -> no cabe en el presupuesto",
        "  RF-09 funcionalidad RF-09 -> no cabe en el presupuesto",
        "  RF-07 funcionalidad RF-07 -> requiere datos o sistemas reales",
        "  RF-08 funcionalidad RF-08 -> no cabe en el presupuesto",
        "",
        "Las tres capas obligatorias estan cubiertas.",
        "",
    ]


def test_variante_sin_contenedor_avisa_de_la_capa_faltante(horas, capsys):
    horas(20)
    pa.informe([f for f in LISTA_CLASE if f["id"] != "RF-03"])
    salida = capsys.readouterr().out
    assert salida.startswith("Pedido: 68.0 h | Presupuesto: 10.0 h (6.8 veces lo disponible)")
    assert "  RF-06 funcionalidad RF-06 [otra, 3.0 h]" in salida
    assert "ATENCION: capas obligatorias sin cubrir: contenedor" in salida


def test_variante_de_15_horas_deja_fuera_el_contenedor(horas, capsys):
    horas(15)
    pa.informe(LISTA_CLASE)
    salida = capsys.readouterr().out
    assert salida.startswith("Pedido: 71.0 h | Presupuesto: 7.5 h (9.5 veces lo disponible)")
    assert "DENTRO DEL MVP (7.0 h):" in salida
    assert "RF-03 funcionalidad RF-03 -> no cabe en el presupuesto" in salida
    assert "ATENCION: capas obligatorias sin cubrir: contenedor" in salida


def test_un_sistema_real_nunca_entra_aunque_sea_imprescindible_y_sobren_horas(horas):
    horas(1000)
    dentro, fuera, _ = pa.recortar(LISTA_CLASE)
    assert "RF-04" not in [f["id"] for f in dentro]
    assert dict((f["id"], m) for f, m in fuera)["RF-04"] == "requiere datos o sistemas reales"


def test_un_imprescindible_va_antes_que_un_deseable_mas_barato(horas):
    horas(10)  # neto 5,0
    lista = [_f("A", 1, "otra", "deseable", False), _f("B", 5, "api", "imprescindible", False)]
    dentro, fuera, usado = pa.recortar(lista)
    assert [f["id"] for f in dentro] == ["B"] and usado == 5.0
    assert [f["id"] for f, _ in fuera] == ["A"]


def test_lo_que_calza_justo_en_el_limite_entra(horas):
    horas(20)  # neto 10,0
    dentro, _, usado = pa.recortar([_f("A", 10, "api", "imprescindible", False)])
    assert [f["id"] for f in dentro] == ["A"] and usado == 10.0


def test_la_lista_del_proyecto_cubre_las_tres_capas_con_30_horas():
    assert pa.HORAS_DISPONIBLES == 30
    dentro, fuera, usado = pa.recortar(pa.funcionalidades)
    assert sorted(f["id"] for f in dentro) == ["RF-01", "RF-02", "RF-03", "RF-04", "RNF-03"]
    assert usado == 14.5
    assert pa.CAPAS_OBLIGATORIAS == {f["capa"] for f in dentro} - {"otra"}
    assert dict((f["id"], m) for f, m in fuera) == {
        "RF-05": "no cabe en el presupuesto", "RF-06": "no cabe en el presupuesto",
        "RF-07": "requiere datos o sistemas reales"}
    assert sum(pa.horas_reales(f) for f in pa.funcionalidades) == 49.5


def test_los_cajones_de_la_ficha_coinciden_con_el_presupuesto():
    """Lo que entra al MVP en el presupuesto es el Imprescindible de la ficha (el contenedor es el RNF-03)."""
    import re
    ficha = (RAIZ / "docs" / "ficha_diseno_funcional.md").read_text(encoding="utf-8")
    cajon = {nombre: set(re.findall(r"RF-\d{2}", re.search(rf"(?m)^{nombre}:(.*)$", ficha).group(1)))
             for nombre in ("Imprescindible", "Deseable", "Fuera de alcance")}
    dentro, fuera, _ = pa.recortar(pa.funcionalidades)
    assert {f["id"] for f in dentro if f["id"].startswith("RF-")} == cajon["Imprescindible"]
    assert {f["id"] for f, _ in fuera} == cajon["Deseable"] | cajon["Fuera de alcance"]


def test_importar_el_script_no_imprime_nada(capsys):
    spec = importlib.util.spec_from_file_location("presupuesto_otra_vez", SCRIPT)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    assert capsys.readouterr().out == ""


def test_ejecutado_como_script_imprime_el_informe():
    r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0
    assert r.stdout.startswith("Pedido: 49.5 h | Presupuesto: 15.0 h (3.3 veces lo disponible)")
    assert "DENTRO DEL MVP (14.5 h):" in r.stdout
    assert r.stdout.rstrip().endswith("Las tres capas obligatorias estan cubiertas.")
