"""Componente ModeloSimulado (modo simulado del Bloque 40): que fragmentos del contexto usa en la respuesta."""
from langchain_core.messages import HumanMessage, SystemMessage

from servicio.simulacion import ModeloSimulado


def responder(contexto):
    mensajes = [SystemMessage(content="instrucciones"), HumanMessage(content=f"<contexto>\n{contexto}\n</contexto>\n\nPregunta: x")]
    return ModeloSimulado().invoke(mensajes).content


def test_con_un_fragmento_lo_usa_y_lo_cita():
    assert responder("[1] Plazo de 4 dias.") == "Plazo de 4 dias. [1]"


def test_con_varios_fragmentos_los_une_y_cita_cada_uno():
    texto = responder("[1] Plazo de 4 dias.\n\n[2] Escalar en 2 horas.")
    assert texto == "Plazo de 4 dias. [1] Escalar en 2 horas. [2]"


def test_sin_fragmentos_dice_que_el_contexto_no_alcanza():
    assert responder("(sin contexto recuperado)") == "El contexto no alcanza para responder esa pregunta."
