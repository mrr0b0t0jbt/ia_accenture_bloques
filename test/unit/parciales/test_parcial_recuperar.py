"""Componente recuperar: recuperacion.recuperar con un indice falso."""
import pytest
from dobles import TEXTO_LIMPIO, VectorstoreFalso, doc

from recuperacion import MAX_K, PreguntaInvalida, recuperar


def test_ordena_del_mas_al_menos_parecido():
    indice = VectorstoreFalso([(doc("lejano", "b.pdf"), 0.9), (doc(TEXTO_LIMPIO), 0.1), (doc("medio", "c.pdf"), 0.5)])
    distancias = [distancia for _, distancia in recuperar(indice, "pregunta", 3)]
    assert distancias == [0.1, 0.5, 0.9]


def test_pasa_la_pregunta_y_k_al_indice():
    indice = VectorstoreFalso([(doc(TEXTO_LIMPIO), 0.1)])
    recuperar(indice, "pregunta", 2)
    assert indice.llamadas == [("pregunta", 2)]


@pytest.mark.parametrize("pregunta", ["", "   ", None, "x" * 501])
def test_rechaza_una_pregunta_invalida_sin_consultar_el_indice(pregunta):
    indice = VectorstoreFalso([])
    with pytest.raises(PreguntaInvalida):
        recuperar(indice, pregunta)
    assert indice.llamadas == []


@pytest.mark.parametrize("k", [0, MAX_K + 1, True, "3"])
def test_rechaza_un_k_fuera_de_rango(k):
    with pytest.raises(ValueError):
        recuperar(VectorstoreFalso([]), "pregunta", k)


def test_contrato_cada_resultado_es_documento_y_distancia_decimal():
    indice = VectorstoreFalso([(doc(TEXTO_LIMPIO), 1), (doc("otro", "b.pdf"), 2)])
    resultados = recuperar(indice, "pregunta", 2)
    assert isinstance(resultados, list) and len(resultados) == 2
    for documento, distancia in resultados:
        assert isinstance(documento.page_content, str)
        assert isinstance(documento.metadata["fuente"], str)
        assert isinstance(distancia, float)
