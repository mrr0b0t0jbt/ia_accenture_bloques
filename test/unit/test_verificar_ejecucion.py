"""Bloque 40: verificar_ejecucion.py detecta los cinco problemas de la clase y pasa con la ejecucion sana (sin red)."""
import httpx2
import pytest

import ejecutar_escenarios as ee
import verificar_ejecucion as ve

ENCABEZADO = "# Bitácora de ajustes\n\n| Iteración | Qué falló | Palanca | Cambio | Antes | Después | Decisión |\n|---|---|---|---|---|---|---|\n"
FILA_1 = "| 1 | E-04 | configuración | agregar envío | 9 de 12 | 11 de 12 | conservar |\n"
FILA_2 = "| 2 | E-07 | prompt | pedir todo el contexto | 11 de 12 | 14 de 14 | conservar |\n"


def resultados(total=14, fallan=()):
    return [
        {"id": f"E-{n:02d}", "estado": 200, "motivos": ["falla"] if f"E-{n:02d}" in fallan else []}
        for n in range(1, total + 1)
    ]


def escenario(id_, categoria):
    return {"id": id_, "categoria": categoria, "descripcion": "x", "pregunta": "x", "estado": 200, "contiene": []}


def conjunto_sano():
    categorias = ["frecuente", "variante", "compuesta", "fuera de alcance", "sin mezcla", "error esperado", "control"]
    return [escenario(f"E-{n:02d}", categorias[n % len(categorias)]) for n in range(14)]


class RespuestaSalud:
    status_code = 200


@pytest.fixture
def sano(monkeypatch, tmp_path):
    """Ejecucion sana: 14 escenarios en 7 categorias, bitacora coherente, servicios arriba y 14 de 14."""
    bitacora = tmp_path / "bitacora.md"
    bitacora.write_text(ENCABEZADO + FILA_1 + FILA_2, encoding="utf-8")
    monkeypatch.setattr(ve, "BITACORA", bitacora)
    monkeypatch.setattr(ve, "ESCENARIOS", conjunto_sano())
    monkeypatch.setattr(ve.httpx2, "get", lambda url, timeout: RespuestaSalud())
    monkeypatch.setattr(ee, "correr", lambda destino="interfaz": resultados())
    return bitacora


def correr_verificador(capsys):
    ok = ve.ejecutar()
    lineas = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith(("PASA", "FALLA"))]
    return ok, lineas


def estados(lineas):
    return [ln.split()[0] for ln in lineas]


def test_la_ejecucion_sana_cumple_las_cinco(sano, capsys):
    ok, lineas = correr_verificador(capsys)
    assert ok is True
    assert estados(lineas) == ["PASA"] * 5
    assert "14 escenarios en 7 categorias" in lineas[0]
    assert "2 iteraciones, 2 con mejora conservada" in lineas[1]
    assert "dos corridas iguales; 14 de 14 como en la bitácora" in lineas[4]


def test_caso_1_identificadores_repetidos_y_sin_control(sano, monkeypatch, capsys):
    conjunto = conjunto_sano()
    conjunto[1]["id"] = conjunto[0]["id"]
    for e in conjunto:
        if e["categoria"] == "control":
            e["categoria"] = "variante"
    monkeypatch.setattr(ve, "ESCENARIOS", conjunto)
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert estados(lineas) == ["FALLA", "PASA", "PASA", "PASA", "PASA"]
    assert "hay identificadores repetidos" in lineas[0]
    assert "faltan las categorias ['control']" in lineas[0]


def test_caso_2_fila_a_medias_en_la_bitacora(sano, capsys):
    fila_a_medias = "| 2 | E-07 | prompt | pedir todo el contexto | 11 casos |  | conservar |\n"
    sano.write_text(ENCABEZADO + FILA_1.replace("conservar", "descartar") + fila_a_medias, encoding="utf-8")
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "FALLA", "PASA", "PASA", "FALLA"]
    assert "iteracion 2: vacio ['Después']" in lineas[1]
    assert "la bitácora no tiene una iteración conservada" in lineas[4]


def test_caso_3_la_bitacora_dice_otra_cifra_que_la_corrida(sano, capsys):
    sano.write_text(ENCABEZADO + FILA_1 + FILA_2.replace("14 de 14", "12 de 12"), encoding="utf-8")
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "PASA", "PASA", "PASA", "FALLA"]
    assert "la bitácora dice 12 de 12 y la corrida da 14 de 14" in lineas[4]


def test_caso_4_con_la_interfaz_detenida_falla_eje_3_y_no_ejecuta_los_escenarios(sano, monkeypatch, capsys):
    def get(url, timeout):
        if "8081" in url:
            raise httpx2.ConnectError("sin respuesta")
        return RespuestaSalud()

    def no_debe_correr(destino="interfaz"):
        raise AssertionError("EJE-4 y EJE-5 no deben ejecutar escenarios si la solucion no responde")

    monkeypatch.setattr(ve.httpx2, "get", get)
    monkeypatch.setattr(ee, "correr", no_debe_correr)
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "PASA", "FALLA"]
    assert "interfaz: no responde" in lineas[2]


def test_caso_5_un_cambio_descartado_en_el_codigo_rompe_eje_4_y_eje_5(sano, monkeypatch, capsys):
    monkeypatch.setattr(ee, "correr", lambda destino="interfaz": resultados(fallan=("E-09", "E-10")))
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "PASA", "PASA", "FALLA", "FALLA"]
    assert "12 de 14; fallan ['E-09', 'E-10']" in lineas[3]
    assert "la bitácora dice 14 de 14 y la corrida da 12 de 14" in lineas[4]


def test_dos_corridas_distintas_se_detectan(sano, monkeypatch, capsys):
    corridas = iter([resultados(), resultados(fallan=("E-03",))] * 2)
    monkeypatch.setattr(ee, "correr", lambda destino="interfaz": next(corridas))
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert "dos corridas dieron resultados distintos" in lineas[4]


def test_sin_bitacora_falla_eje_2_nombrando_el_archivo(sano, capsys):
    sano.unlink()
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert "no existe" in lineas[1]


def test_una_decision_fuera_del_vocabulario_se_senala(sano, capsys):
    sano.write_text(ENCABEZADO + FILA_1 + FILA_2.replace("conservar", "mantener"), encoding="utf-8")
    ok, lineas = correr_verificador(capsys)
    assert "Decisión debe ser conservar o descartar" in lineas[1]


def test_una_excepcion_dentro_de_una_comprobacion_no_detiene_a_las_demas(sano, monkeypatch, capsys):
    def rota(destino="interfaz"):
        raise RuntimeError("boom")

    monkeypatch.setattr(ee, "correr", rota)
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert len(lineas) == 5
    assert "error: RuntimeError" in lineas[3]


def test_sin_ninguna_mejora_conservada_falla_eje_2(sano, capsys):
    sin_mejora = "| 2 | E-07 | prompt | pedir todo el contexto | 11 de 12 | 11 de 12 | conservar |\n"
    sano.write_text(ENCABEZADO + FILA_1.replace("conservar", "descartar") + sin_mejora, encoding="utf-8")
    ok, lineas = correr_verificador(capsys)
    assert ok is False
    assert "ninguna iteracion conservada mejoró el resultado" in lineas[1]


def test_una_mejora_descartada_no_cuenta_como_mejora_conservada(sano, capsys):
    sano.write_text(ENCABEZADO + FILA_1.replace("conservar", "descartar") + FILA_2.replace("conservar", "descartar"), encoding="utf-8")
    ok, lineas = correr_verificador(capsys)
    assert "ninguna iteracion conservada mejoró el resultado" in lineas[1]


def test_la_bitacora_real_de_la_entrega_cumple_las_reglas_de_forma(monkeypatch):
    """La bitacora del repo (docs/bitacora_ajustes.md) pasa EJE-2 con la lectura real, sin servicios."""
    from pathlib import Path

    monkeypatch.setattr(ve, "BITACORA", Path(__file__).resolve().parents[2] / "docs" / "bitacora_ajustes.md")
    ok, evidencia = ve.bitacora_completa()
    assert ok is True, evidencia
    assert "con mejora conservada" in evidencia


def test_los_escenarios_reales_cumplen_la_forma_pedida():
    ok, evidencia = ve.escenarios_completos()
    assert ok is True, evidencia
