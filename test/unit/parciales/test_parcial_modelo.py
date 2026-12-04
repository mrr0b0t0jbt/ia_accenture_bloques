"""Componente modelo (inyectado): consulta_rag.responder_consulta con un modelo falso."""
import pytest
from dobles import ModeloFalso
from langchain_core.messages import AIMessage

from consulta_rag import responder_consulta

PREPARACION = {"mensajes": [], "citas": {1: "manual.pdf"}, "huella_prompt": "huella"}


def test_devuelve_el_texto_del_mensaje():
    resultado = responder_consulta(PREPARACION, ModeloFalso("Devoluciones en 30 dias [1]."))
    assert resultado["respuesta"] == "Devoluciones en 30 dias [1]."


def test_con_bloques_se_queda_solo_con_el_texto():
    contenido = [{"type": "thinking", "thinking": "razono"}, {"type": "text", "text": "Hola [1]."}]
    resultado = responder_consulta(PREPARACION, ModeloFalso(contenido))
    assert resultado["respuesta"] == "Hola [1]."


def test_marca_la_respuesta_cortada_por_max_tokens():
    assert responder_consulta(PREPARACION, ModeloFalso(stop_reason="max_tokens"))["truncado"] is True
    assert responder_consulta(PREPARACION, ModeloFalso())["truncado"] is False


def test_un_modelo_que_falla_relanza_el_error():
    class ModeloRoto:
        def invoke(self, mensajes):
            raise RuntimeError("falla simulada")

    with pytest.raises(RuntimeError):
        responder_consulta(PREPARACION, ModeloRoto())


def test_cuenta_una_sola_llamada_al_modelo():
    modelo = ModeloFalso()
    responder_consulta(PREPARACION, modelo)
    assert modelo.llamadas == 1


def test_contrato_la_respuesta_trae_las_claves_prometidas():
    resultado = responder_consulta(PREPARACION, ModeloFalso())
    assert set(resultado) == {"respuesta", "citas", "admite_falta_de_contexto", "consumo", "truncado", "mensaje"}
    assert isinstance(resultado["respuesta"], str)
    assert isinstance(resultado["truncado"], bool)
    assert isinstance(resultado["mensaje"], AIMessage)
