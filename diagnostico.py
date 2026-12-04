"""Diagnostico en proceso de la cadena RAG (Bloque 39): ejecuta un paso a la vez con dobles y dice cual falla.

Sin red, sin claves, sin .env y sin el indice real. Solo imprime tipos y cantidades, nunca el contenido de los
documentos ni de las respuestas. Se detiene en el primer paso que falla (codigo de salida 1).

Uso:
  python diagnostico.py
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
for ruta in (RAIZ / "src", RAIZ):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

from langchain_core.documents import Document  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

import consulta_rag  # noqa: E402
import defensa_inyeccion  # noqa: E402
import recuperacion  # noqa: E402
import servicio_rag  # noqa: E402
from contratos import Preparacion, SalidaConsulta, exigir  # noqa: E402

PREGUNTA = "Cual es el plazo de devolucion?"
PRECIOS = (0.000002, 0.00001)


class IndiceFalso:
    def similarity_search_with_score(self, pregunta, k):
        documentos = [
            Document(page_content="Devoluciones en 30 dias desde la compra.", metadata={"fuente": "manual.pdf"}),
            Document(page_content="Envios en 5 dias habiles.", metadata={"fuente": "envios.pdf"}),
        ]
        return [(d, 0.1 * (n + 1)) for n, d in enumerate(documentos)][:k]


class ModeloFalso:
    def invoke(self, mensajes):
        usos = {"input_tokens": 210, "output_tokens": 18, "total_tokens": 228}
        return AIMessage(content="Devoluciones en 30 dias [1].", usage_metadata=usos)


def _recuperar():
    resultados = recuperacion.recuperar(IndiceFalso(), PREGUNTA, 2)
    return resultados, f"lista de {len(resultados)} par(es) (documento, distancia)"


def _filtrar(resultados):
    limpios, descartados = defensa_inyeccion.filtrar_documentos([d for d, _ in resultados])
    return limpios, f"{len(limpios)} limpio(s), {len(descartados)} descartado(s)"


def _mensajes(limpios):
    contexto, citas = recuperacion.formatear_contexto(limpios)
    mensajes = defensa_inyeccion.construir_mensajes(PREGUNTA, contexto)
    return {"mensajes": mensajes, "citas": citas}, f"{len(mensajes)} mensaje(s), {len(citas)} cita(s) posibles"


def _modelo(armado):
    preparacion = {**armado, "huella_prompt": "diagnostico"}
    resultado = consulta_rag.responder_consulta(preparacion, ModeloFalso(), None, PRECIOS)
    largo = len(resultado["respuesta"])
    return resultado, f"respuesta de {largo} caracteres"


def _citas(resultado, armado):
    citas = recuperacion.extraer_citas(resultado["respuesta"], armado["citas"])
    validas, invalidas = len(citas["validas"]), len(citas["invalidas"])
    return citas, f"{validas} valida(s), {invalidas} invalida(s)"


def _preparacion():
    preparacion = consulta_rag.preparar_consulta(PREGUNTA, IndiceFalso(), 2)
    exigir(Preparacion, preparacion, "preparar_consulta")
    return preparacion, "cumple su contrato"


def _consultar():
    salida = servicio_rag.consultar(PREGUNTA, IndiceFalso(), ModeloFalso(), 2, None, PRECIOS)
    exigir(SalidaConsulta, salida, "consultar")
    estado, fuentes = salida["estado"], len(salida["fuentes"])
    return salida, f"estado {estado}, {fuentes} fuente(s)"


def diagnosticar():
    """Devuelve la lista de (paso, ok, detalle) hasta el primer fallo."""
    estado = {}
    pasos = [
        ("recuperar", lambda: _recuperar()),
        ("filtrar_documentos", lambda: _filtrar(estado["recuperar"])),
        ("construir_mensajes", lambda: _mensajes(estado["filtrar_documentos"])),
        ("modelo", lambda: _modelo(estado["construir_mensajes"])),
        ("extraer_citas", lambda: _citas(estado["modelo"], estado["construir_mensajes"])),
        ("preparar_consulta", lambda: _preparacion()),
        ("consultar", lambda: _consultar()),
    ]
    informe = []
    for nombre, paso in pasos:
        try:
            valor, detalle = paso()
        except Exception as error:
            informe.append((nombre, False, f"{type(error).__name__}: {error}"))
            return informe
        estado[nombre] = valor
        informe.append((nombre, True, detalle))
    return informe


def main():
    informe = diagnosticar()
    for nombre, ok, detalle in informe:
        marca = "ok   " if ok else "FALLA"
        print(f"{marca} {nombre} -> {detalle}")
    return 0 if all(ok for _, ok, _ in informe) else 1


if __name__ == "__main__":
    sys.exit(main())
