"""Componente IndiceSimulado (modo simulado del Bloque 40): que fragmentos recupera para cada pregunta."""
import pytest

from servicio.simulacion import IndiceSimulado


def fuentes(pregunta, k=3):
    return [d.metadata["fuente"] for d, _ in IndiceSimulado().similarity_search_with_score(pregunta, k)]


def test_excepcion_con_tilde_trae_el_fragmento_de_excepciones():
    assert fuentes("¿Cómo se pide una excepción?") == ["excepciones.md"]


def test_sin_palabras_clave_no_recupera_nada():
    assert fuentes("Venden gift cards?") == []


def test_una_pregunta_de_escalamiento_no_trae_el_fragmento_de_parcheo():
    assert fuentes("En cuanto tiempo se escala una vulnerabilidad critica?") == ["escalamiento.md"]


def test_una_excepcion_de_parcheo_trae_el_fragmento_de_excepciones_primero():
    assert fuentes("Que se necesita para una excepcion de parcheo?")[0] == "excepciones.md"


def test_una_pregunta_sobre_un_aviso_critico_no_trae_el_aviso_del_fabricante():
    assert fuentes("Cual es el plazo para mitigar un aviso critico?") == ["politica_parcheo.md"]


def test_a_quien_se_avisa_trae_el_fragmento_de_escalamiento():
    assert fuentes("A quien se avisa de una vulnerabilidad critica?") == ["escalamiento.md"]


def test_cuantos_dias_para_el_parche_trae_el_fragmento_de_parcheo():
    assert fuentes("En cuantos dias hay que aplicar el parche critico?") == ["politica_parcheo.md"]


@pytest.mark.parametrize(
    "pregunta,fuente",
    [
        ("PLAZO DE PARCHEO", "politica_parcheo.md"),
        ("Hay que mitigar algo?", "politica_parcheo.md"),
        ("Que dice el fabricante?", "aviso_cve_2099_10002.md"),
        ("Y la cola de mensajes?", "aviso_cve_2099_10002.md"),
        ("Quien es el responsable?", "escalamiento.md"),
        ("Que es una excepcion?", "excepciones.md"),
        ("Que aprobacion se pide?", "excepciones.md"),
    ],
)
def test_cada_palabra_clave_trae_su_fragmento(pregunta, fuente):
    assert fuentes(pregunta) == [fuente]


def test_k_limita_la_cantidad_de_fragmentos():
    pregunta = "Cual es el plazo de parcheo y a quien se escala?"
    assert len(fuentes(pregunta, k=3)) == 2
    assert len(fuentes(pregunta, k=1)) == 1


def test_el_fragmento_con_mas_coincidencias_queda_primero():
    assert fuentes("plazo de mitigacion y escalamiento") == ["politica_parcheo.md", "escalamiento.md"]
