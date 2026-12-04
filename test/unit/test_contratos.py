"""Bloque 39: contratos entre los pasos de la cadena RAG y su efecto en servicio_rag y en el 500 del servicio."""
import logging

import pytest
from fastapi.testclient import TestClient
from langchain_core.documents import Document

import servicio_rag
from consulta_rag import preparar_consulta
from contratos import ContratoIncumplido, Preparacion, SalidaConsulta, exigir
from servicio import logica
from servicio.main import app
from verificar_servicio import PREGUNTA, ModeloFalso, crear_indice_falso

CANARIO = "CANARIO-B39-3f7a"


def _salida(**cambios):
    base = {"respuesta": "texto", "fuentes": ["a.md"], "trace_id": "t1", "estado": "respondida", "truncado": False}
    base.update(cambios)
    return base


def test_exigir_acepta_una_salida_valida():
    exigir(SalidaConsulta, _salida(), "consultar")


def test_exigir_rechaza_un_tipo_incorrecto_nombrando_componente_y_campo():
    with pytest.raises(ContratoIncumplido) as info:
        exigir(SalidaConsulta, _salida(respuesta=5), "consultar")
    assert "consultar no cumple su contrato" in str(info.value)
    assert "respuesta" in str(info.value)


def test_exigir_rechaza_una_clave_sobrante():
    with pytest.raises(ContratoIncumplido) as info:
        exigir(SalidaConsulta, _salida(contenido="x"), "consultar")
    assert "contenido" in str(info.value)


def test_exigir_rechaza_una_clave_faltante():
    salida = _salida()
    del salida["trace_id"]
    with pytest.raises(ContratoIncumplido) as info:
        exigir(SalidaConsulta, salida, "consultar")
    assert "trace_id" in str(info.value)


def test_exigir_rechaza_un_estado_desconocido():
    with pytest.raises(ContratoIncumplido):
        exigir(SalidaConsulta, _salida(estado="quizas"), "consultar")


def test_exigir_es_estricto_con_los_tipos():
    with pytest.raises(ContratoIncumplido):
        exigir(SalidaConsulta, _salida(truncado="true"), "consultar")


def test_el_mensaje_nunca_incluye_el_valor_recibido():
    with pytest.raises(ContratoIncumplido) as info:
        exigir(SalidaConsulta, _salida(respuesta=[CANARIO], estado=CANARIO), "consultar")
    assert CANARIO not in str(info.value)


def test_la_preparacion_real_cumple_su_contrato(tmp_path):
    preparacion = preparar_consulta(PREGUNTA, crear_indice_falso(tmp_path / "indice"), 2)
    exigir(Preparacion, preparacion, "preparar_consulta")
    assert isinstance(preparacion["resultados"][0][0], Document)


def test_una_preparacion_incompleta_no_cumple_su_contrato(tmp_path):
    preparacion = preparar_consulta(PREGUNTA, crear_indice_falso(tmp_path / "indice"), 2)
    del preparacion["huella_prompt"]
    with pytest.raises(ContratoIncumplido) as info:
        exigir(Preparacion, preparacion, "preparar_consulta")
    assert "huella_prompt" in str(info.value)


def test_una_preparacion_con_clave_sobrante_no_cumple_su_contrato(tmp_path):
    preparacion = preparar_consulta(PREGUNTA, crear_indice_falso(tmp_path / "indice"), 2)
    preparacion["contenido"] = "x"
    with pytest.raises(ContratoIncumplido) as info:
        exigir(Preparacion, preparacion, "preparar_consulta")
    assert "contenido" in str(info.value)


def test_consultar_exige_el_contrato_de_preparar_consulta(monkeypatch, tmp_path):
    def _rota(*args, **kwargs):
        return {"mensajes": [], "citas": {}}

    monkeypatch.setattr(servicio_rag, "preparar_consulta", _rota)
    with pytest.raises(ContratoIncumplido) as info:
        servicio_rag.consultar(PREGUNTA, crear_indice_falso(tmp_path / "indice"), ModeloFalso(), 2)
    assert "preparar_consulta no cumple su contrato" in str(info.value)


def test_ejecutar_servicio_exige_el_contrato_de_consultar(monkeypatch):
    monkeypatch.setattr(servicio_rag, "consultar", lambda *args, **kwargs: _salida(respuesta=None))
    with pytest.raises(ContratoIncumplido) as info:
        servicio_rag.ejecutar_servicio(PREGUNTA, None, None)
    assert "consultar no cumple su contrato" in str(info.value)


def test_un_contrato_incumplido_da_500_generico_y_el_detalle_va_al_log(monkeypatch, caplog, tmp_path):
    logica.configurar(crear_indice_falso(tmp_path / "indice"), ModeloFalso(), k=2)
    try:
        monkeypatch.setattr(servicio_rag, "consultar", lambda *args, **kwargs: _salida(respuesta=[CANARIO]))
        cliente = TestClient(app, raise_server_exceptions=False)
        with caplog.at_level(logging.ERROR, logger="servicio"):
            r = cliente.post("/consultas", json={"pregunta": PREGUNTA})
    finally:
        logica.reiniciar()
    assert r.status_code == 500
    assert r.json() == {"codigo": "error_interno", "mensaje": "Ocurrio un error inesperado."}
    registro = " ".join(x.getMessage() for x in caplog.records if x.name == "servicio")
    assert "consultar no cumple su contrato" in registro
    assert CANARIO not in registro
    assert CANARIO not in r.text
