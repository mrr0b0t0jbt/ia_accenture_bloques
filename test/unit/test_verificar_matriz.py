"""Pruebas del verificador de la Matriz de Pruebas (MAT-1 a MAT-6) y de la exencion declarada de MAT-3."""
from pathlib import Path

import pytest

import ejecutar_matriz
import verificar_matriz as v
from servicio import logica


@pytest.fixture(autouse=True)
def estado_de_logica():
    """main() abre el cliente simulado, que inyecta falsos en servicio.logica (global): se restaura lo que habia."""
    antes = logica._dependencias
    yield
    logica._dependencias = antes


def escenario(id_="MP-01", tipo="valido", cubre=("RF-01",), esperado=None):
    return {
        "id": id_,
        "tipo": tipo,
        "escenario": "x",
        "peticion": {"metodo": "GET", "ruta": "/salud"},
        "esperado": esperado or {"estado": 200, "contiene": ["ok"]},
        "cubre": list(cubre),
    }


def matriz_valida():
    return [
        escenario("MP-01", "valido"),
        escenario("MP-02", "invalido"),
        escenario("MP-03", "borde"),
        escenario("MP-04", "borde"),
    ]


def resultado(id_="MP-01", estado=200, res="PASA", hallazgo=None):
    return {"id": id_, "estado": estado, "resultado": res, "hallazgo": hallazgo}


def test_mat1_acepta_una_matriz_completa():
    assert v.estructura(matriz_valida())[0] is True


def test_mat1_detecta_pocos_escenarios():
    ok, evidencia = v.estructura(matriz_valida()[:3])
    assert ok is False and "hay 3, se piden 4" in evidencia


def test_mat1_detecta_tipo_faltante():
    m = matriz_valida()
    m[2]["tipo"] = m[3]["tipo"] = "valido"
    ok, evidencia = v.estructura(m)
    assert ok is False and "faltan tipos ['borde']" in evidencia


def test_mat1_detecta_id_repetido_campo_faltante_y_tipo_desconocido():
    m = matriz_valida()
    m[1]["id"] = "MP-01"
    del m[2]["cubre"]
    m[3]["tipo"] = "raro"
    ok, evidencia = v.estructura(m)
    assert not ok
    assert "id repetido" in evidencia and "faltan ['cubre']" in evidencia and "tipo 'raro'" in evidencia


def test_mat2_exige_algo_mas_que_el_estado():
    m = matriz_valida()
    m[0]["esperado"] = {"estado": 404}
    ok, evidencia = v.esperado_verificable(m)
    assert not ok and "MP-01: solo comprueba el estado" in evidencia
    m[0]["esperado"] = {"estado": 404, "fuentes": []}
    assert v.esperado_verificable(m)[0]


def test_mat2_exige_estado():
    m = matriz_valida()
    m[0]["esperado"] = {"contiene": ["x"]}
    assert "MP-01: sin estado" in v.esperado_verificable(m)[1]


@pytest.fixture
def ficha(tmp_path, monkeypatch):
    ruta = tmp_path / "ficha.md"
    ruta.write_text("- RF-01: a\n- RF-03: b\n- CA-01 (RF-01): c\nImprescindible: RF-01, RF-03\nDeseable: RF-05\n", encoding="utf-8")
    monkeypatch.setattr(v, "FICHA", str(ruta))
    return ruta


def test_mat3_pasa_si_cada_imprescindible_tiene_escenario(ficha):
    m = matriz_valida()
    m[1]["cubre"] = ["RF-03", "CA-01"]
    assert v.trazabilidad(m)[0] is True


def test_mat3_detecta_codigo_inexistente_e_imprescindible_sin_escenario(ficha):
    m = matriz_valida()
    m[1]["cubre"] = ["RF-09"]
    ok, evidencia = v.trazabilidad(m)
    assert not ok
    assert "MP-02: RF-09 no esta en la ficha" in evidencia and "imprescindibles sin escenario: ['RF-03']" in evidencia


def test_mat3_detecta_escenario_que_no_cubre_nada(ficha):
    m = matriz_valida()
    m[0]["cubre"] = []
    assert "MP-01: no cubre nada" in v.trazabilidad(m)[1]


def test_mat3_sin_ficha_falla_con_mensaje(monkeypatch):
    monkeypatch.setattr(v, "FICHA", "/no/existe.md")
    assert v.trazabilidad(matriz_valida()) == (False, "no existe /no/existe.md")


def test_mat3_acepta_la_exencion_declarada_con_motivo(ficha):
    ok, evidencia = v.trazabilidad(matriz_valida(), {"RF-03": "no hay endpoint para esto todavia"})
    assert ok and "RF-03" in evidencia


@pytest.mark.parametrize(
    "exentos, texto",
    [
        ({"RF-03": "corto"}, "motivo de la exencion demasiado corto"),
        ({"RF-05": "motivo suficientemente largo"}, "RF-05: exento pero no es imprescindible"),
        ({"RF-01": "motivo suficientemente largo", "RF-03": "motivo suficientemente largo"}, "RF-01: exento pero tiene escenario"),
    ],
)
def test_mat3_rechaza_exenciones_mal_declaradas(ficha, exentos, texto):
    ok, evidencia = v.trazabilidad(matriz_valida(), exentos)
    assert not ok and texto in evidencia


def test_mat3_una_exencion_no_tapa_otro_imprescindible_sin_escenario(ficha):
    ficha.write_text(ficha.read_text(encoding="utf-8").replace("RF-01, RF-03", "RF-01, RF-03, CA-01"), encoding="utf-8")
    ok, evidencia = v.trazabilidad(matriz_valida(), {"RF-03": "motivo suficientemente largo"})
    assert not ok and "['CA-01']" in evidencia


def test_mat3_la_ficha_sin_linea_imprescindible_falla(ficha):
    ficha.write_text("- RF-01: a\n", encoding="utf-8")
    assert "la ficha no tiene la linea 'Imprescindible:'" in v.trazabilidad(matriz_valida())[1]


def test_mat4_detecta_registro_viejo_ausente_o_sin_huella(tmp_path):
    m = matriz_valida()
    ruta = tmp_path / "r.md"
    assert v.registro_vigente(m, ruta)[1] == f"no existe {ruta}"
    ruta.write_text("sin huella", encoding="utf-8")
    assert v.registro_vigente(m, ruta) == (False, "el registro no trae huella")
    ruta.write_text("Huella de la matriz: 000000000000\n", encoding="utf-8")
    assert "la matriz es" in v.registro_vigente(m, ruta)[1]
    ruta.write_text(f"Huella de la matriz: {v.huella(m)}\n", encoding="utf-8")
    assert v.registro_vigente(m, ruta)[0] is True


def test_mat5_solo_acepta_limitaciones_declaradas():
    larga = "declarada con una decision escrita"
    assert v.clasificadas([resultado()]) == (True, "ninguna falla")
    ok = v.clasificadas([resultado(res="FALLA", hallazgo={"clasificacion": "limitacion", "decision": larga})])
    assert ok == (True, "1 limitacion(es) declarada(s)")
    assert "falla sin clasificar" in v.clasificadas([resultado(res="FALLA")])[1]
    assert "defecto abierta" in v.clasificadas([resultado(res="FALLA", hallazgo={"clasificacion": "defecto", "decision": larga})])[1]
    assert "expectativa abierta" in v.clasificadas([resultado(res="FALLA", hallazgo={"clasificacion": "expectativa", "decision": larga})])[1]
    assert "decision demasiado corta" in v.clasificadas([resultado(res="FALLA", hallazgo={"clasificacion": "limitacion", "decision": "corta"})])[1]
    assert "sin clasificar" in v.clasificadas([resultado(res="FALLA", hallazgo={"clasificacion": "otra", "decision": larga})])[1]


def test_mat6_detecta_cualquier_5xx():
    assert v.sin_errores_5xx([resultado(estado=422)])[0]
    ok, evidencia = v.sin_errores_5xx([resultado(estado=200), resultado("MP-02", 500)])
    assert not ok and "MP-02" in evidencia


def test_la_matriz_real_del_repositorio_cumple_las_seis(tmp_path, monkeypatch, capsys):
    """Independiente del registro versionado: se genera uno nuevo en tmp_path y la ficha se lee por ruta absoluta."""
    raiz = Path(__file__).resolve().parents[2]
    monkeypatch.setattr(v, "FICHA", str(raiz / "docs" / "ficha_diseno_funcional.md"))
    monkeypatch.chdir(tmp_path)
    nombre = "matriz_pruebas"
    matriz = v.cargar(nombre)
    resultados = v.ejecutar(v.abrir_cliente(), matriz)
    ejecutar_matriz.escribir_registro(resultados, matriz, v.registro_de(nombre))
    assert v.main([]) == 0
    assert "6 de 6 comprobaciones cumplidas" in capsys.readouterr().out
