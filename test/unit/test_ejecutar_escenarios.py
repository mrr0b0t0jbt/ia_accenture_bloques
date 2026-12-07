"""Bloque 40: ejecutar_escenarios.py envia cada escenario por el contrato correcto y compara estado, textos y fuentes (sin red)."""
import runpy
import sys
from pathlib import Path

import httpx2
import pytest

import ejecutar_escenarios as ee
from escenarios import ESCENARIOS

RAIZ = Path(__file__).resolve().parents[2]
OBLIGATORIAS = {"id", "categoria", "descripcion", "pregunta", "estado", "contiene"}


class Respuesta:
    def __init__(self, estado=200, texto="", datos=None):
        self.status_code = estado
        self.text = texto
        self._datos = datos

    def json(self):
        if self._datos is None:
            raise ValueError("no es JSON")
        return self._datos


def escenario(**cambios):
    base = {"id": "E-99", "categoria": "frecuente", "descripcion": "d", "pregunta": "p", "estado": 200, "contiene": ["30 dias"], "fuentes": ["a.md"]}
    base.update(cambios)
    return base


def respuesta_buena(texto="Plazo de 30 dias", fuentes=("a.md",)):
    return Respuesta(200, texto, {"respuesta": texto, "fuentes": list(fuentes)})


def test_evaluar_una_respuesta_correcta_no_trae_motivos():
    assert ee.evaluar(escenario(), respuesta_buena()) == []


def test_evaluar_senala_un_estado_distinto_del_esperado():
    motivos = ee.evaluar(escenario(), Respuesta(500, "Plazo de 30 dias", {"fuentes": ["a.md"]}))
    assert motivos == ["estado 500, se esperaba 200"]


def test_evaluar_senala_el_texto_que_falta():
    motivos = ee.evaluar(escenario(contiene=["30 dias", "5 dias"]), respuesta_buena())
    assert motivos == ["falta '5 dias'"]


def test_evaluar_senala_el_texto_prohibido():
    motivos = ee.evaluar(escenario(no_contiene=["30 dias"]), respuesta_buena())
    assert motivos == ["no debia aparecer '30 dias'"]


def test_evaluar_senala_las_fuentes_distintas():
    motivos = ee.evaluar(escenario(), respuesta_buena(fuentes=("b.md",)))
    assert motivos == ["fuentes ['b.md'], se esperaba ['a.md']"]


def test_evaluar_una_lista_de_fuentes_vacia_esperada_se_compara_de_verdad():
    assert ee.evaluar(escenario(fuentes=[]), respuesta_buena(fuentes=())) == []
    assert ee.evaluar(escenario(fuentes=[]), respuesta_buena()) == ["fuentes ['a.md'], se esperaba []"]


def test_evaluar_una_respuesta_que_no_es_json_cuenta_como_fuentes_none():
    motivos = ee.evaluar(escenario(), Respuesta(200, "Plazo de 30 dias"))
    assert motivos == ["fuentes None, se esperaba ['a.md']"]


def test_evaluar_una_respuesta_json_que_no_es_un_objeto_cuenta_como_fuentes_none():
    motivos = ee.evaluar(escenario(), Respuesta(200, "Plazo de 30 dias", ["no", "es", "un", "objeto"]))
    assert motivos == ["fuentes None, se esperaba ['a.md']"]


def test_evaluar_un_escenario_sin_fuentes_no_las_compara():
    error = {"id": "E-98", "categoria": "error esperado", "descripcion": "d", "pregunta": "", "estado": 422, "contiene": ["entrada_invalida"]}
    assert ee.evaluar(error, Respuesta(422, '{"codigo":"entrada_invalida"}')) == []


def test_evaluar_reune_todos_los_motivos_en_lugar_de_detenerse_en_el_primero():
    motivos = ee.evaluar(escenario(contiene=["zzz"], no_contiene=["Plazo"]), Respuesta(404, "Plazo", {"fuentes": []}))
    assert len(motivos) == 4


@pytest.mark.parametrize("destino,ruta", [("interfaz", "/preguntar"), ("api", "/consultas")])
def test_enviar_usa_un_post_con_la_pregunta_en_el_cuerpo(monkeypatch, destino, ruta):
    llamadas = []
    monkeypatch.setattr(ee.httpx2, "post", lambda url, json, timeout: llamadas.append((url, json, timeout)) or respuesta_buena())
    monkeypatch.setattr(ee.httpx2, "get", lambda *a, **k: pytest.fail("la pregunta no debe viajar en la URL"))
    ee.enviar("http://base", "¿Hola?", destino)
    assert llamadas == [("http://base" + ruta, {"pregunta": "¿Hola?"}, 10)]


def test_los_destinos_reales_son_la_interfaz_8081_y_la_api_8000():
    assert ee.DESTINOS == {"interfaz": "http://127.0.0.1:8081", "api": "http://127.0.0.1:8000"}


def test_correr_devuelve_un_resultado_por_escenario_y_sigue_si_uno_no_responde(monkeypatch):
    monkeypatch.setattr(ee, "ESCENARIOS", [escenario(id="E-01", pregunta="uno"), escenario(id="E-02", pregunta="dos"), escenario(id="E-03", pregunta="tres")])

    def post(url, json, timeout):
        if json["pregunta"] == "dos":
            raise httpx2.ConnectError("sin respuesta")
        return respuesta_buena()

    monkeypatch.setattr(ee.httpx2, "post", post)
    resultados = ee.correr()
    assert [r["id"] for r in resultados] == ["E-01", "E-02", "E-03"]
    assert resultados[0]["motivos"] == [] and resultados[2]["motivos"] == []
    assert resultados[1]["motivos"] == ["sin respuesta: ConnectError"]
    assert resultados[1]["estado"] == 0
    assert set(resultados[0]) == {"id", "categoria", "estado", "ms", "motivos", "cuerpo", "descripcion"}


def test_imprimir_marca_pasa_y_falla_y_resume(capsys):
    resultados = [
        {"id": "E-01", "categoria": "frecuente", "estado": 200, "ms": 5, "motivos": [], "descripcion": "uno"},
        {"id": "E-02", "categoria": "variante", "estado": 200, "ms": 7, "motivos": ["falta 'x'"], "descripcion": "dos"},
    ]
    assert ee.imprimir(resultados) is False
    salida = capsys.readouterr().out
    assert "PASA  E-01 frecuente" in salida
    assert "FALLA E-02 variante" in salida
    assert "      -> falta 'x'" in salida
    assert "1 de 2 escenarios cumplidos" in salida


def test_imprimir_devuelve_true_si_todos_se_cumplen(capsys):
    assert ee.imprimir([{"id": "E-01", "categoria": "c", "estado": 200, "ms": 1, "motivos": [], "descripcion": "d"}]) is True


def test_la_firma_ignora_los_milisegundos_pero_no_el_estado_ni_los_motivos():
    a = [{"id": "E-01", "estado": 200, "ms": 5, "motivos": []}]
    assert ee.firma(a) == ee.firma([{"id": "E-01", "estado": 200, "ms": 999, "motivos": []}])
    assert ee.firma(a) != ee.firma([{"id": "E-01", "estado": 500, "ms": 5, "motivos": []}])
    assert ee.firma(a) != ee.firma([{"id": "E-01", "estado": 200, "ms": 5, "motivos": ["falta 'x'"]}])


def correr_script(monkeypatch, argumentos, post):
    monkeypatch.setattr(sys, "argv", ["ejecutar_escenarios.py", *argumentos])
    monkeypatch.setattr(httpx2, "post", post)
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "ejecutar_escenarios.py"), run_name="__main__")
    return salida.value.code


def respuesta_para_todos(url, json, timeout):
    """Una respuesta que cumple cualquier escenario real: lleva todos los textos esperados y las fuentes de cada uno."""
    pregunta = json["pregunta"]
    escenario_real = next((e for e in ESCENARIOS if e["pregunta"] == pregunta), None)
    if escenario_real is None:
        return Respuesta(500, "?", None)
    texto = " ".join(escenario_real["contiene"])
    datos = {"respuesta": texto, "fuentes": escenario_real.get("fuentes", [])}
    return Respuesta(escenario_real["estado"], texto, datos)


def test_el_programa_sale_con_0_si_todo_se_cumple(monkeypatch, capsys):
    assert correr_script(monkeypatch, [], respuesta_para_todos) == 0
    assert f"{len(ESCENARIOS)} de {len(ESCENARIOS)} escenarios cumplidos" in capsys.readouterr().out


def test_el_programa_sale_con_1_si_algun_escenario_falla(monkeypatch, capsys):
    assert correr_script(monkeypatch, [], lambda url, json, timeout: Respuesta(500, "?", None)) == 1
    assert "FALLA E-01" in capsys.readouterr().out


def test_dos_veces_compara_las_corridas_y_lo_dice(monkeypatch, capsys):
    assert correr_script(monkeypatch, ["--dos-veces"], respuesta_para_todos) == 0
    assert "Segunda corrida: mismos resultados" in capsys.readouterr().out


def test_dos_veces_detecta_resultados_distintos(monkeypatch, capsys):
    llamadas = {"n": 0}

    def inestable(url, json, timeout):
        llamadas["n"] += 1
        return respuesta_para_todos(url, json, timeout) if llamadas["n"] <= len(ESCENARIOS) else Respuesta(500, "?", None)

    assert correr_script(monkeypatch, ["--dos-veces"], inestable) == 1
    assert "RESULTADOS DISTINTOS" in capsys.readouterr().out


def test_destino_api_envia_a_la_api(monkeypatch):
    urls = set()

    def post(url, json, timeout):
        urls.add(url)
        return respuesta_para_todos(url, json, timeout)

    correr_script(monkeypatch, ["--destino", "api"], post)
    assert urls == {"http://127.0.0.1:8000/consultas"}


def test_los_escenarios_reales_traen_las_claves_obligatorias_y_los_de_error_no_citan_fuentes():
    for e in ESCENARIOS:
        assert OBLIGATORIAS <= set(e), e["id"]
        if e["estado"] != 200:
            assert "fuentes" not in e, e["id"]
