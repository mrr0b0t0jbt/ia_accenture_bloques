"""Pruebas del ejecutor de la Matriz de Pruebas (Bloque 42): la herramienta que juzga el servicio tambien se prueba."""
from types import SimpleNamespace

import pytest

import ejecutar_matriz
from servicio import logica
from ejecutar_matriz import (
    escribir_registro,
    ejecutar,
    huella,
    motivos_de_falla,
    resumen,
)


@pytest.fixture(autouse=True)
def estado_de_logica():
    """abrir_cliente() inyecta el simulado en servicio.logica (global): se restaura lo que habia."""
    antes = logica._dependencias
    yield
    logica._dependencias = antes


def respuesta(estado, texto, datos=None):
    def json():
        if datos is None:
            raise ValueError("no es JSON")
        return datos

    return SimpleNamespace(status_code=estado, text=texto, json=json)


def test_cumple_cuando_estado_y_contenido_coinciden():
    esperado = {"estado": 200, "contiene": ["30 dias"]}
    assert motivos_de_falla(esperado, respuesta(200, "30 dias")) == []


def test_avisa_del_estado_distinto():
    esperado = {"estado": 422, "contiene": ["pedido_id"]}
    assert motivos_de_falla(esperado, respuesta(200, "pedido_id")) == ["estado 200, se esperaba 422"]


def test_avisa_de_lo_que_falta_y_de_lo_que_sobra():
    esperado = {"estado": 200, "contiene": ["a"], "no_contiene": ["b"]}
    assert motivos_de_falla(esperado, respuesta(200, "b")) == ["falta 'a'", "no debia aparecer 'b'"]


def test_compara_las_fuentes_cuando_se_piden():
    esperado = {"estado": 200, "fuentes": []}
    r = respuesta(200, "", {"fuentes": ["manual.pdf"]})
    assert motivos_de_falla(esperado, r) == ["fuentes ['manual.pdf'], se esperaba []"]


def test_las_fuentes_distintas_de_lista_se_reportan_sin_romperse():
    esperado = {"estado": 200, "fuentes": ["a.md"]}
    for r in (respuesta(200, "no json"), respuesta(200, "[]", [])):
        assert motivos_de_falla(esperado, r) == ["fuentes None, se esperaba ['a.md']"]


def test_contrato_los_motivos_son_una_lista_de_textos():
    esperado = {"estado": 200, "contiene": ["x"], "fuentes": []}
    for r in (respuesta(500, ""), respuesta(200, "x", {"fuentes": []})):
        motivos = motivos_de_falla(esperado, r)
        assert isinstance(motivos, list)
        assert all(isinstance(m, str) for m in motivos)


def test_la_huella_cambia_si_cambia_un_escenario():
    uno = [{"id": "MP-01", "esperado": {"estado": 200}}]
    otro = [{"id": "MP-01", "esperado": {"estado": 201}}]
    assert huella(uno) == huella(list(uno))
    assert huella(uno) != huella(otro)
    assert len(huella(uno)) == 12


def test_la_huella_no_depende_del_orden_de_las_claves():
    a = [{"id": "MP-01", "esperado": {"estado": 200, "contiene": ["x"]}}]
    b = [{"esperado": {"contiene": ["x"], "estado": 200}, "id": "MP-01"}]
    assert huella(a) == huella(b)


class ClienteFalso:
    def __init__(self, respuestas):
        self.respuestas = respuestas
        self.llamadas = []

    def request(self, metodo, ruta, json=None):
        self.llamadas.append((metodo, ruta, json))
        r = self.respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


MATRIZ = [
    {
        "id": "MP-01",
        "tipo": "valido",
        "escenario": "salud",
        "peticion": {"metodo": "GET", "ruta": "/salud"},
        "esperado": {"estado": 200},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-02",
        "tipo": "borde",
        "escenario": "pregunta corta",
        "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "x"}},
        "esperado": {"estado": 422},
        "cubre": ["RF-01", "CA-07"],
        "hallazgo": {"clasificacion": "limitacion", "decision": "declarada por una razon concreta"},
    },
]


def test_ejecutar_marca_pasa_y_falla_y_conserva_el_hallazgo():
    cliente = ClienteFalso([respuesta(200, "ok"), respuesta(200, "ok")])
    resultados = ejecutar(cliente, MATRIZ)
    assert [r["resultado"] for r in resultados] == ["PASA", "FALLA"]
    assert resultados[1]["hallazgo"]["clasificacion"] == "limitacion"
    assert resumen(resultados) == (1, 2)
    assert cliente.llamadas[1] == ("POST", "/consultas", {"pregunta": "x"})


def test_una_excepcion_es_entorno_con_estado_cero_y_no_detiene_la_matriz():
    cliente = ClienteFalso([ConnectionError("sin red"), respuesta(422, "")])
    resultados = ejecutar(cliente, MATRIZ)
    assert resultados[0]["estado"] == 0
    assert resultados[0]["motivos"] == ["sin respuesta: ConnectionError"]
    assert resultados[1]["resultado"] == "PASA"


def test_escribir_registro_trae_huella_cifra_y_una_fila_por_escenario(tmp_path):
    cliente = ClienteFalso([respuesta(200, "ok"), respuesta(422, "")])
    resultados = ejecutar(cliente, MATRIZ)
    ruta = tmp_path / "docs" / "matriz.md"
    escribir_registro(resultados, MATRIZ, ruta)
    texto = ruta.read_text(encoding="utf-8")
    assert f"Huella de la matriz: {huella(MATRIZ)}" in texto
    assert "Escenarios: 2 de 2 cumplidos" in texto
    assert texto.count("| MP-0") == 2
    assert "limitacion: declarada por una razon concreta" in texto


def test_la_matriz_del_repositorio_se_ejecuta_en_memoria_sin_5xx():
    matriz = ejecutar_matriz.cargar("matriz_pruebas")
    resultados = ejecutar(ejecutar_matriz.abrir_cliente(), matriz)
    assert len(resultados) == len(matriz)
    assert all(r["estado"] < 500 for r in resultados)
    fallas = [r["id"] for r in resultados if r["resultado"] == "FALLA"]
    assert all(r["hallazgo"] and r["hallazgo"]["clasificacion"] == "limitacion" for r in resultados if r["id"] in fallas)


def test_main_devuelve_uno_si_algun_escenario_falla(monkeypatch, capsys):
    monkeypatch.setattr(ejecutar_matriz, "cargar", lambda nombre: MATRIZ)
    monkeypatch.setattr(ejecutar_matriz, "abrir_cliente", lambda url=None: ClienteFalso([respuesta(200, ""), respuesta(200, "")]))
    assert ejecutar_matriz.main([]) == 1
    assert "Escenarios: 1 de 2 cumplidos" in capsys.readouterr().out


@pytest.mark.parametrize("argumentos, esperado", [(["--matriz", "otra"], "otra"), ([], "matriz_pruebas")])
def test_valor_lee_la_opcion_o_usa_el_valor_por_omision(argumentos, esperado):
    assert ejecutar_matriz.valor(argumentos, "--matriz", "matriz_pruebas") == esperado
