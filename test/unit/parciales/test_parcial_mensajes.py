"""Componente construir_mensajes: defensa_inyeccion.construir_mensajes con texto escrito a mano."""
import pytest
from langchain_core.messages import HumanMessage, SystemMessage

from defensa_inyeccion import construir_mensajes

CONTEXTO = "[1] CANARIO-B39-contexto"


def test_arma_un_mensaje_de_sistema_y_uno_humano_en_ese_orden():
    mensajes = construir_mensajes("Cual es el plazo?", CONTEXTO)
    assert isinstance(mensajes[0], SystemMessage)
    assert isinstance(mensajes[1], HumanMessage)
    assert len(mensajes) == 2


def test_el_contexto_va_solo_en_el_mensaje_humano():
    sistema, humano = construir_mensajes("Cual es el plazo?", CONTEXTO)
    assert "CANARIO-B39-contexto" in humano.content
    assert "CANARIO-B39-contexto" not in sistema.content


def test_la_pregunta_va_en_el_mensaje_humano():
    _, humano = construir_mensajes("Cual es el plazo?", CONTEXTO)
    assert "Cual es el plazo?" in humano.content


@pytest.mark.parametrize("pregunta", ["", "   ", None])
def test_rechaza_una_pregunta_vacia(pregunta):
    with pytest.raises(ValueError):
        construir_mensajes(pregunta, CONTEXTO)


def test_rechaza_un_contexto_que_no_es_texto():
    with pytest.raises(ValueError):
        construir_mensajes("Cual es el plazo?", ["lista"])


def test_contrato_cada_mensaje_tiene_contenido_de_texto():
    for mensaje in construir_mensajes("Cual es el plazo?", CONTEXTO):
        assert isinstance(mensaje.content, str) and mensaje.content
