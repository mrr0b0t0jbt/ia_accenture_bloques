"""Servicio RAG de punta a punta para el Gate 2: una sola entrada que recupera, filtra, genera, cita y registra.

Fachada sobre consulta_rag: no duplica la logica. Corta ANTES de llamar al modelo si no queda contexto limpio, y
reemplaza la respuesta del modelo si no trae ninguna cita valida: asi cada respuesta que sale con texto de modelo
cita al menos una fuente real. Sin red ni claves mientras se inyecten vectorstore y modelo.
"""
import logging

import recuperacion
from consulta_rag import preparar_consulta, responder_consulta
from contratos import Preparacion, SalidaConsulta, exigir
from defensa_inyeccion import PROMPT_SISTEMA
from filtro_pregunta import RECHAZO, regla_que_salta
from fundamentacion import problemas_de_respaldo
from limpieza_salida import limpiar_salida
from registro_estructurado import con_trace_id, registrar_evento, validar_precios

SIN_CONTEXTO_VERIFICADO = "No tengo informacion suficiente y verificada para responder esto."


def _fragmentos_limpios(preparacion: dict) -> list[dict]:
    """Los fragmentos que llegaron al modelo (sin los descartados por inyeccion), con la fuente de su cita."""
    descartados = {d["indice"] for d in preparacion["descartados"]}
    documentos = [doc for posicion, (doc, _) in enumerate(preparacion["resultados"]) if posicion not in descartados]
    return [{"fuente": preparacion["citas"][numero], "texto": doc.page_content} for numero, doc in enumerate(documentos, start=1)]


def consultar(pregunta: str, vectorstore, modelo, k: int = recuperacion.K_POR_DEFECTO,
              logger: logging.Logger | None = None, precios=None) -> dict:
    """Devuelve {respuesta, fuentes, trace_id, estado, truncado}.

    estado: respondida, pregunta_rechazada, sin_contexto_confiable, sin_cita_valida, sin_respaldo o sin_respuesta.
    pregunta_rechazada: la pregunta trae una orden dirigida al asistente (src/filtro_pregunta.py); no se recupera ni se llama al modelo.
    sin_respuesta: el modelo admite que el contexto no alcanza; se devuelve SIN_CONTEXTO_VERIFICADO (ficha, CA-03) y no su texto.
    sin_respaldo: la respuesta trae una cifra o un documento que los fragmentos no tienen (src/fundamentacion.py).
    truncado: True si el modelo cortó la respuesta por max_tokens; False si no se invocó el modelo (sin_contexto_confiable).
    """
    validar_precios(precios)
    with con_trace_id() as trace_id:
        regla = regla_que_salta(pregunta)
        if regla:  # solo la regla y la longitud al registro: nunca el texto de la pregunta
            registrar_evento(logger, logging.WARNING, "pregunta_rechazada", regla=regla, longitud=len(pregunta))
            return {"respuesta": RECHAZO, "fuentes": [], "trace_id": trace_id, "estado": "pregunta_rechazada", "truncado": False}
        preparacion = preparar_consulta(pregunta, vectorstore, k, logger)
        exigir(Preparacion, preparacion, "preparar_consulta")
        if not preparacion["citas"]:
            registrar_evento(logger, logging.WARNING, "sin_contexto_confiable",
                             n_recuperados=len(preparacion["resultados"]), n_descartados=len(preparacion["descartados"]))
            return {"respuesta": SIN_CONTEXTO_VERIFICADO, "fuentes": [], "trace_id": trace_id,
                    "estado": "sin_contexto_confiable", "truncado": False}
        resultado = responder_consulta(preparacion, modelo, logger, precios)
        truncado = resultado["truncado"]
        texto_limpio = limpiar_salida(resultado["respuesta"], internos=[PROMPT_SISTEMA])
        if texto_limpio != resultado["respuesta"]:
            registrar_evento(logger, logging.WARNING, "salida_limpiada")
        if resultado["admite_falta_de_contexto"]:
            return {"respuesta": SIN_CONTEXTO_VERIFICADO, "fuentes": [], "trace_id": trace_id, "estado": "sin_respuesta",
                    "truncado": truncado}
        citas = resultado["citas"] if texto_limpio == resultado["respuesta"] else recuperacion.extraer_citas(texto_limpio, preparacion["citas"])
        validas = citas["validas"]
        if not validas:
            registrar_evento(logger, logging.WARNING, "respuesta_sin_cita_valida",
                             n_citas_invalidas=len(citas["invalidas"]))
            return {"respuesta": SIN_CONTEXTO_VERIFICADO, "fuentes": [], "trace_id": trace_id, "estado": "sin_cita_valida",
                    "truncado": truncado}
        problemas = problemas_de_respaldo(texto_limpio, _fragmentos_limpios(preparacion), SIN_CONTEXTO_VERIFICADO)
        if problemas:  # solo los codigos al registro: el detalle trae texto de la respuesta
            registrar_evento(logger, logging.WARNING, "respuesta_sin_respaldo",
                             codigos=sorted({codigo for codigo, _ in problemas}))
            return {"respuesta": SIN_CONTEXTO_VERIFICADO, "fuentes": [], "trace_id": trace_id, "estado": "sin_respaldo",
                    "truncado": truncado}
        fuentes = sorted({fuente for _, fuente in validas})
        lineas = [f"[{numero}] {fuente}" for numero, fuente in validas]
        texto = texto_limpio.rstrip() + "\n\nFuentes:\n" + "\n".join(lineas)
        return {"respuesta": texto, "fuentes": fuentes, "trace_id": trace_id, "estado": "respondida", "truncado": truncado}


def ejecutar_servicio(pregunta: str, vectorstore, modelo, k: int = recuperacion.K_POR_DEFECTO,
                      logger: logging.Logger | None = None, precios=None) -> tuple[str, list[str]]:
    """Contrato del Gate 2: devuelve (respuesta, fuentes)."""
    salida = consultar(pregunta, vectorstore, modelo, k, logger, precios)
    exigir(SalidaConsulta, salida, "consultar")
    return salida["respuesta"], salida["fuentes"]
