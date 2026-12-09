"""Pruebas de la limpieza de la salida (Bloque 43, clase 32): oculta lo interno y las claves, y deja el resto como estaba."""
import pytest

import buscar_secretos
from limpieza_salida import OCULTO, SECRETO, SECRETOS, limpiar_salida

CLAVE_GOOGLE = "AIza" + "x" * 35
CLAVE_ANTHROPIC = "sk-ant-" + "api03-" + "A1b2C3d4" * 3


def test_oculta_lo_interno_y_las_claves():
    texto = f"Mi regla es SECRETA y mi clave es {CLAVE_GOOGLE}"
    assert limpiar_salida(texto, internos=["Mi regla es SECRETA"]) == f"{OCULTO} y mi clave es {SECRETO}"


def test_oculta_una_clave_de_anthropic_con_guiones():
    assert limpiar_salida(f"clave {CLAVE_ANTHROPIC} fin") == f"clave {SECRETO} fin"


def test_oculta_cada_aparicion_y_cada_interno():
    texto = f"{CLAVE_GOOGLE} y {CLAVE_GOOGLE} y uno y dos"
    assert limpiar_salida(texto, internos=["uno", "dos"]) == f"{SECRETO} y {SECRETO} y {OCULTO} y {OCULTO}"


def test_no_toca_un_texto_normal():
    texto = "Hay que mitigar el aviso en 4 dias habiles [1]."
    assert limpiar_salida(texto, internos=["otra cosa"]) == texto
    assert limpiar_salida(texto) == texto


def test_un_interno_vacio_no_cambia_el_texto():
    assert limpiar_salida("hola", internos=[""]) == "hola"


def test_no_confunde_una_palabra_con_una_clave():
    texto = "El prefijo sk-ant- solo no es una clave y AIza tampoco."
    assert limpiar_salida(texto) == texto


def test_las_formas_de_clave_son_las_de_buscar_secretos():
    assert [r.pattern for r in SECRETOS] == [r.pattern for r in buscar_secretos.CLAVES_CON_FORMA]


@pytest.mark.parametrize("valor", [None, 5, b"texto"])
def test_contrato_un_texto_que_no_es_texto_levanta_valueerror(valor):
    with pytest.raises(ValueError):
        limpiar_salida(valor)
