"""Errores de negocio. La presentación los traduce al formato uniforme de error de la API."""

from typing import Any


class ErrorNegocio(Exception):
    codigo = "ERROR_NEGOCIO"
    http_status = 400

    def __init__(self, mensaje: str, detalle: dict[str, Any] | None = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.detalle = detalle or {}


class NoEncontradoError(ErrorNegocio):
    codigo = "NO_ENCONTRADO"
    http_status = 404


class ConflictoError(ErrorNegocio):
    codigo = "CONFLICTO"
    http_status = 409


class TransicionInvalidaError(ConflictoError):
    codigo = "TRANSICION_INVALIDA"


class ReglaNegocioError(ConflictoError):
    codigo = "REGLA_NEGOCIO"


class ValidacionError(ErrorNegocio):
    codigo = "VALIDACION"
    http_status = 422


class NoAutorizadoError(ErrorNegocio):
    codigo = "NO_AUTORIZADO"
    http_status = 401


class ProhibidoError(ErrorNegocio):
    codigo = "PROHIBIDO"
    http_status = 403
