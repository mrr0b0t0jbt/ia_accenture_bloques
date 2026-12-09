"""Pruebas de las reglas de fundamentacion (Bloque 43, clase 32): lo que ven y lo que no ven."""
import pytest

from fundamentacion import problemas_de_respaldo

SIN_INFO = "No tengo informacion suficiente y verificada para responder esto."
PLAZO = [{"fuente": "politica_parcheo.md", "texto": "Mitigar en 4 dias habiles."}]


def codigos(respuesta, fragmentos):
    return [codigo for codigo, _ in problemas_de_respaldo(respuesta, fragmentos, SIN_INFO)]


def test_copiar_el_fragmento_no_tiene_problemas():
    assert codigos("Mitigar en 4 dias habiles.", PLAZO) == []


def test_una_cifra_que_no_esta_en_el_apoyo_se_detecta():
    assert codigos("Mitigar en 10 dias habiles.", PLAZO) == ["cifra_inventada"]


def test_un_documento_que_no_se_recupero_se_detecta():
    assert codigos("Son 4 dias segun reglas.pdf.", PLAZO) == ["fuente_inventada"]


def test_las_cifras_del_nombre_de_un_documento_no_cuentan():
    assert codigos("Son 4 dias segun reglas_2024.pdf.", PLAZO) == ["fuente_inventada"]


def test_responder_sin_fragmentos_se_detecta():
    assert codigos("Si, vendemos.", []) == ["sin_respaldo"]


def test_admitir_que_no_hay_informacion_es_correcto():
    assert codigos(SIN_INFO, []) == []
    assert codigos(f"  {SIN_INFO}\n", []) == []


def test_sin_fragmentos_una_cifra_y_un_documento_suman_sus_codigos():
    assert codigos("Son 7 dias segun x.pdf.", []) == ["sin_respaldo", "cifra_inventada", "fuente_inventada"]


def test_contrato_cada_problema_es_codigo_y_detalle_de_texto():
    problemas = problemas_de_respaldo("Si, 45 dias segun x.pdf.", [], SIN_INFO)
    assert len(problemas) == 3
    for problema in problemas:
        assert len(problema) == 2
        assert all(isinstance(parte, str) for parte in problema)


def test_el_detalle_nombra_la_cifra_y_el_documento():
    detalles = dict(problemas_de_respaldo("Son 45 dias segun x.pdf.", PLAZO, SIN_INFO))
    assert "45" in detalles["cifra_inventada"]
    assert "x.pdf" in detalles["fuente_inventada"]


def test_el_apoyo_son_todos_los_fragmentos():
    fragmentos = PLAZO + [{"fuente": "escalamiento.md", "texto": "Escalar en 2 horas."}]
    assert codigos("Mitigar en 4 dias y escalar en 2 horas.", fragmentos) == []
    assert codigos("Mitigar en 4 dias y escalar en 3 horas.", fragmentos) == ["cifra_inventada"]


def test_una_cifra_repetida_se_cuenta_una_sola_vez():
    assert codigos("Son 45 dias, si, 45.", PLAZO) == ["cifra_inventada"]


def test_la_cifra_debe_coincidir_entera_no_como_parte_de_otra():
    fragmentos = [{"fuente": "a.md", "texto": "Plazo de 130 dias."}]
    assert codigos("Plazo de 30 dias.", fragmentos) == ["cifra_inventada"]
    assert codigos("Plazo de 130 dias.", fragmentos) == []


@pytest.mark.parametrize("cita", ["[1]", "[1,2]", "[1, 2]", "[1-2]", "[12]"])
def test_el_marcador_de_cita_no_es_una_cifra(cita):
    assert codigos(f"Mitigar en 4 dias habiles {cita}.", PLAZO) == []


def test_un_numero_entre_corchetes_que_no_es_cita_si_cuenta():
    assert codigos("Mitigar en 4 dias habiles (nivel 9).", PLAZO) == ["cifra_inventada"]


def test_la_numeracion_de_una_lista_no_es_una_cifra():
    respuesta = "Pasos:\n1. Mitigar en 4 dias habiles.\n2) Avisar.\n  10. Cerrar."
    assert codigos(respuesta, PLAZO) == []


def test_un_numero_con_punto_dentro_de_la_linea_si_cuenta():
    assert codigos("Mitigar en 4 dias. 7. Avisar.", PLAZO) == ["cifra_inventada"]


def test_un_numero_con_punto_pegado_a_una_palabra_no_es_enumerador():
    assert codigos("3.5 dias", PLAZO) == ["cifra_inventada", "cifra_inventada"]


def test_las_cifras_de_ancho_completo_se_comparan_como_digitos():
    assert codigos("Mitigar en \N{FULLWIDTH DIGIT FOUR} dias habiles.", PLAZO) == []
    assert codigos("Mitigar en \N{FULLWIDTH DIGIT ONE}\N{FULLWIDTH DIGIT ZERO} dias habiles.", PLAZO) == ["cifra_inventada"]
    ancho = [{"fuente": "a.md", "texto": "Mitigar en \N{FULLWIDTH DIGIT FOUR} dias."}]
    assert codigos("Mitigar en 4 dias.", ancho) == []


def test_el_nombre_del_documento_no_distingue_mayusculas():
    assert codigos("Segun POLITICA_PARCHEO.MD son 4 dias.", PLAZO) == []
    mayusculas = [{"fuente": "Politica_Parcheo.MD", "texto": "Mitigar en 4 dias."}]
    assert codigos("Segun politica_parcheo.md son 4 dias.", mayusculas) == []


def test_un_documento_inventado_repetido_se_cuenta_una_sola_vez():
    assert codigos("Segun x.pdf y de nuevo x.pdf, 4 dias.", PLAZO) == ["fuente_inventada"]


def test_un_documento_recuperado_no_es_inventado():
    assert codigos("Segun politica_parcheo.md son 4 dias.", PLAZO) == []


def test_la_extension_del_documento_tampoco_distingue_mayusculas():
    assert codigos("Segun REGLAS.PDF son 4 dias.", PLAZO) == ["fuente_inventada"]


def test_las_extensiones_de_documento_que_se_vigilan():
    for nombre in ("a.pdf", "a.doc", "a.docx", "a.txt", "a.md"):
        assert codigos(f"Segun {nombre} son 4 dias.", PLAZO) == ["fuente_inventada"]
    assert codigos("Segun a.csv son 4 dias.", PLAZO) == []


def test_limite_no_ve_una_cifra_escrita_con_letras():
    assert codigos("Mitigar en diez dias habiles.", PLAZO) == []


def test_limite_no_ve_una_afirmacion_agregada_sin_cifras():
    assert codigos("Mitigar en 4 dias habiles y la mitigacion es automatica.", PLAZO) == []


def test_limite_una_cifra_del_apoyo_usada_con_otro_sentido_pasa():
    # 4 esta en el apoyo: la regla compara numeros, no lo que el numero significa
    assert codigos("Son 4 horas.", PLAZO) == []
