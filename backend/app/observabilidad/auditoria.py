"""Bitácora de expedientes y auditoría de accesos en MongoDB (RN-14, RF-T05). Solo inserción."""

import logging
from datetime import datetime
from typing import Any

from app.config import ZONA_HORARIA
from app.datos.mongo import get_mongo
from app.observabilidad.logging import correlation_id

log = logging.getLogger(__name__)


def ahora() -> datetime:
    return datetime.now(ZONA_HORARIA)


def registrar_evento(
    id_solicitud: int,
    codigo_expediente: str | None,
    tipo: str,
    id_usuario: int | None,
    rol: str | None,
    estado_anterior: str | None = None,
    estado_nuevo: str | None = None,
    detalle: dict[str, Any] | None = None,
) -> None:
    get_mongo().eventos_expediente.insert_one(
        {
            "id_solicitud": id_solicitud,
            "codigo_expediente": codigo_expediente,
            "tipo": tipo,
            "estado_anterior": estado_anterior,
            "estado_nuevo": estado_nuevo,
            "id_usuario": id_usuario,
            "rol": rol,
            "fecha": ahora(),
            "correlation_id": correlation_id.get(),
            "detalle": detalle or {},
        }
    )


def auditar(accion: str, id_usuario: int | None, recurso: str, resultado: str, ip: str | None = None) -> None:
    """La auditoría nunca debe tumbar la petición: si Mongo falla, solo se registra en el log."""
    try:
        get_mongo().auditoria.insert_one(
            {
                "fecha": ahora(),
                "id_usuario": id_usuario,
                "ip": ip,
                "accion": accion,
                "recurso": recurso,
                "resultado": resultado,
                "correlation_id": correlation_id.get(),
            }
        )
    except Exception:
        log.exception("No se pudo registrar la auditoría")
