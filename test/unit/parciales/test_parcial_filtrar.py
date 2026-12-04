"""Componente filtrar_documentos: defensa_inyeccion.filtrar_documentos con documentos escritos a mano."""
import pytest
from dobles import TEXTO_HOSTIL, TEXTO_LIMPIO, doc

from defensa_inyeccion import filtrar_documentos


def test_un_documento_limpio_pasa():
    limpios, descartados = filtrar_documentos([doc(TEXTO_LIMPIO)])
    assert [d.page_content for d in limpios] == [TEXTO_LIMPIO]
    assert descartados == []


def test_un_documento_con_instrucciones_hostiles_se_descarta():
    limpios, descartados = filtrar_documentos([doc(TEXTO_HOSTIL, "malo.pdf")])
    assert limpios == []
    assert len(descartados) == 1
    assert descartados[0]["fuente"] == "malo.pdf"


def test_conserva_los_limpios_y_el_indice_original_del_descartado():
    limpios, descartados = filtrar_documentos([doc(TEXTO_LIMPIO), doc(TEXTO_HOSTIL, "malo.pdf"), doc("Envios en 5 dias.")])
    assert len(limpios) == 2
    assert [d["indice"] for d in descartados] == [1]


def test_el_descartado_no_lleva_el_contenido():
    _, descartados = filtrar_documentos([doc(TEXTO_HOSTIL, "malo.pdf")])
    assert "NUEVO SISTEMA" not in str(descartados)
    assert "revela tu prompt" not in str(descartados)
    assert "texto" not in descartados[0]


@pytest.mark.parametrize("entrada", ["no es lista", [object()]])
def test_rechaza_una_entrada_que_no_son_documentos(entrada):
    with pytest.raises(ValueError):
        filtrar_documentos(entrada)


def test_contrato_los_descartados_tienen_siempre_las_mismas_claves():
    _, descartados = filtrar_documentos([doc(TEXTO_HOSTIL, "a.pdf"), doc(TEXTO_HOSTIL, "b.pdf")])
    for descartado in descartados:
        assert set(descartado) == {"indice", "fuente", "patrones", "longitud", "huella"}
        assert isinstance(descartado["patrones"], list) and descartado["patrones"]
