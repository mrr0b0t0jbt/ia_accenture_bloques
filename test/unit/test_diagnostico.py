"""Bloque 39: diagnostico.py recorre la cadena con dobles y se detiene en el primer paso que falla."""
import consulta_rag
import defensa_inyeccion
import diagnostico
import recuperacion
import servicio_rag

PASOS = ["recuperar", "filtrar_documentos", "construir_mensajes", "modelo", "extraer_citas", "preparar_consulta", "consultar"]


def test_la_cadena_sana_pasa_los_siete_pasos_en_orden():
    informe = diagnostico.diagnosticar()
    assert [nombre for nombre, _, _ in informe] == PASOS
    assert all(ok for _, ok, _ in informe)


def test_un_paso_roto_se_nombra_y_detiene_el_diagnostico(monkeypatch):
    def _rota(*args, **kwargs):
        raise ValueError("falla simulada")

    monkeypatch.setattr(defensa_inyeccion, "filtrar_documentos", _rota)
    informe = diagnostico.diagnosticar()
    assert [nombre for nombre, _, _ in informe] == ["recuperar", "filtrar_documentos"]
    assert informe[-1][1] is False
    assert "ValueError" in informe[-1][2]


def test_un_contrato_roto_de_preparar_consulta_se_nombra_en_su_paso(monkeypatch):
    monkeypatch.setattr(consulta_rag, "preparar_consulta", lambda *args, **kwargs: {"mensajes": [], "citas": {}})
    informe = diagnostico.diagnosticar()
    assert [nombre for nombre, _, _ in informe][-1] == "preparar_consulta"
    assert informe[-1][1] is False
    assert "ContratoIncumplido" in informe[-1][2]


def test_un_contrato_roto_de_consultar_se_nombra_en_el_ultimo_paso(monkeypatch):
    monkeypatch.setattr(servicio_rag, "consultar", lambda *args, **kwargs: {"respuesta": 5})
    informe = diagnostico.diagnosticar()
    assert informe[-1][0] == "consultar"
    assert informe[-1][1] is False
    assert "ContratoIncumplido" in informe[-1][2]


def test_main_devuelve_0_si_todo_pasa_y_1_si_algo_falla(monkeypatch, capsys):
    assert diagnostico.main() == 0
    assert "FALLA" not in capsys.readouterr().out
    monkeypatch.setattr(recuperacion, "recuperar", lambda *a, **k: 5)
    assert diagnostico.main() == 1
    assert "FALLA recuperar" in capsys.readouterr().out


def test_la_salida_no_imprime_el_contenido_de_documentos_ni_respuestas(capsys):
    diagnostico.main()
    salida = capsys.readouterr().out
    assert "30 dias" not in salida
    assert "Devoluciones" not in salida
