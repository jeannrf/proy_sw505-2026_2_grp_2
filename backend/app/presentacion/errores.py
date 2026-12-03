"""Formato uniforme de errores: {"error": {"codigo", "mensaje", "detalle", "correlation_id"}}."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.negocio.dominio.errores import ErrorNegocio
from app.observabilidad.logging import correlation_id

log = logging.getLogger(__name__)


def _respuesta(status: int, codigo: str, mensaje: str, detalle: Any = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content=jsonable_encoder(
            {
                "error": {
                    "codigo": codigo,
                    "mensaje": mensaje,
                    "detalle": detalle or {},
                    "correlation_id": correlation_id.get(),
                }
            }
        ),
    )


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorNegocio)
    async def _negocio(_: Request, exc: ErrorNegocio) -> JSONResponse:
        return _respuesta(exc.http_status, exc.codigo, exc.mensaje, exc.detalle)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
        campos = [{"campo": ".".join(str(p) for p in e["loc"][1:]), "mensaje": e["msg"]} for e in exc.errors()]
        primero = campos[0] if campos else {"campo": "", "mensaje": ""}
        return _respuesta(
            422, "VALIDACION", f"Dato inválido en '{primero['campo']}': {primero['mensaje']}", {"campos": campos}
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _respuesta(exc.status_code, "HTTP", str(exc.detail))

    @app.exception_handler(Exception)
    async def _inesperado(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Error no controlado")
        return _respuesta(500, "ERROR_INTERNO", "Ocurrió un error inesperado. Intente nuevamente.")
