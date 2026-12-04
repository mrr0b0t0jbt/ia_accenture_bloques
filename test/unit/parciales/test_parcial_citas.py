"""Componente citas: recuperacion.extraer_citas con textos escritos a mano."""
import pytest

from recuperacion import extraer_citas

CITAS = {1: "manual.pdf", 2: "envios.pdf"}


def test_una_cita_valida_trae_su_fuente():
    assert extraer_citas("Plazo de 30 dias [1].", CITAS)["validas"] == [(1, "manual.pdf")]


def test_una_cita_que_no_existe_es_invalida():
    resultado = extraer_citas("Segun [7].", CITAS)
    assert resultado["validas"] == []
    assert resultado["invalidas"] == [7]


def test_sin_corchetes_marca_sin_citas():
    assert extraer_citas("No cito nada.", CITAS)["sin_citas"] is True


def test_no_repite_una_cita_valida():
    assert extraer_citas("Es asi [1] y tambien [1].", CITAS)["validas"] == [(1, "manual.pdf")]


TILDE = "\N{GRAVE ACCENT}"


@pytest.mark.parametrize("texto", ["Ejemplo en codigo: " + TILDE + "[1]" + TILDE, TILDE * 3 + "\n[1]\n" + TILDE * 3])
def test_ignora_lo_que_parece_cita_dentro_de_codigo(texto):
    assert extraer_citas(texto, CITAS)["validas"] == []


def test_acepta_listas_y_rangos():
    assert [n for n, _ in extraer_citas("Ver [1, 2].", CITAS)["validas"]] == [1, 2]
    assert [n for n, _ in extraer_citas("Ver [1-2].", CITAS)["validas"]] == [1, 2]


def test_contrato_devuelve_validas_invalidas_y_sin_citas():
    resultado = extraer_citas("Ver [1] y [9].", CITAS)
    assert set(resultado) == {"validas", "invalidas", "sin_citas"}
    assert all(isinstance(n, int) and isinstance(f, str) for n, f in resultado["validas"])
    assert all(isinstance(n, int) for n in resultado["invalidas"])
    assert isinstance(resultado["sin_citas"], bool)
