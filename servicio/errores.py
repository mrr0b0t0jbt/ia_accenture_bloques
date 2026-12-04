"""Formato único de error del servicio: todo error sale como {"codigo", "mensaje"} y, en los 422, "campos".

El 422 no repite el valor recibido y el 500 no devuelve el detalle de la excepción: solo su tipo va al registro "servicio".
"""
import logging

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from contratos import ContratoIncumplido
from recuperacion import PreguntaInvalida

logger = logging.getLogger("servicio")
CODIGOS = {404: "no_encontrado", 405: "metodo_no_permitido"}


def error(estado, codigo, mensaje, headers=None, **extra):
    contenido = {"codigo": codigo, "mensaje": mensaje, **extra}
    return JSONResponse(status_code=estado, content=contenido, headers=headers)


async def entrada_invalida(request, exc):
    campos = []
    for e in exc.errors():
        partes = [p for p in e["loc"][1:] if isinstance(p, str)]
        campos.append({"campo": ".".join(partes) or "cuerpo", "problema": e["msg"]})
    return error(422, "entrada_invalida", "La peticion no cumple el formato esperado.", campos=campos)


async def pregunta_invalida(request, exc):
    """Una pregunta que llegó a la lógica sin pasar por Consulta: mismo 422 que la validación de entrada."""
    return error(422, "entrada_invalida", "La peticion no cumple el formato esperado.",
                 campos=[{"campo": "pregunta", "problema": str(exc)}])


async def error_http(request, exc):
    codigo = CODIGOS.get(exc.status_code, f"http_{exc.status_code}")
    return error(exc.status_code, codigo, str(exc.detail), headers=getattr(exc, "headers", None))


async def error_interno(request, exc):
    # el mensaje de un ContratoIncumplido lleva componente, campo y problema, nunca el valor recibido
    detalle = str(exc) if isinstance(exc, ContratoIncumplido) else type(exc).__name__
    logger.error("error interno en %s %s: %s", request.method, request.url.path, detalle)
    return error(500, "error_interno", "Ocurrio un error inesperado.")


def registrar(app):
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(PreguntaInvalida, pregunta_invalida)
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(Exception, error_interno)
