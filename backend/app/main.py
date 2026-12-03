"""Punto de entrada de la API de SiMuLiF."""

import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text

from app.config import get_settings
from app.datos.db import get_engine
from app.datos.mongo import get_mongo
from app.documentos.almacenamiento import get_minio
from app.integracion.simulados import notificador
from app.negocio.casos_uso.consultas import ETIQUETA_ESTADO
from app.negocio.eventos.bus import ExpedienteCambioEstado, bus
from app.observabilidad.auditoria import registrar_evento
from app.observabilidad.logging import configurar_logging, correlation_id
from app.presentacion import rutas_internas, rutas_solicitante
from app.presentacion.errores import registrar_manejadores

settings = get_settings()
configurar_logging(settings.log_level)
log = logging.getLogger("simulif")
if settings.jwt_secret.startswith(("desarrollo-", "cambiar_")) or len(settings.jwt_secret) < 32:
    log.warning("JWT_SECRET es el valor por defecto o es muy corto: cámbielo en deploy/.env antes de producción")


# ------------------------------------------------------------------ Suscriptores del bus (Observer)
def _bitacora(ev: ExpedienteCambioEstado) -> None:
    registrar_evento(
        ev.id_solicitud,
        ev.codigo_expediente,
        "CAMBIO_ESTADO",
        ev.id_usuario,
        ev.rol,
        ev.estado_anterior,
        ev.estado_nuevo,
        ev.detalle,
    )


def _notificar(ev: ExpedienteCambioEstado) -> None:
    codigo = ev.codigo_expediente or f"solicitud {ev.id_solicitud}"
    notificador.notificar(
        ev.correo_solicitante,
        f"Su expediente {codigo} cambió de estado",
        f"Estado actual: {ETIQUETA_ESTADO[ev.estado_nuevo]}. Revise el detalle en SiMuLiF.",
        ev.id_solicitud,
    )


bus.suscribir(ExpedienteCambioEstado, _bitacora)
bus.suscribir(ExpedienteCambioEstado, _notificar)  # RN-13


# ------------------------------------------------------------------ Aplicación
app = FastAPI(
    title="SiMuLiF API",
    description="Sistema Municipal de Licencias de Funcionamiento - SW505 2026-2, grupo 2",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
registrar_manejadores(app)


@app.middleware("http")
async def correlation(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    cid = request.headers.get("X-Correlation-Id") or uuid.uuid4().hex
    token = correlation_id.set(cid)
    try:
        respuesta = await call_next(request)
    finally:
        correlation_id.reset(token)
    respuesta.headers["X-Correlation-Id"] = cid
    return respuesta


app.include_router(rutas_solicitante.router, prefix="/api/v1")
app.include_router(rutas_internas.router, prefix="/api/v1")

Instrumentator(excluded_handlers=["/api/health", "/api/metrics"]).instrument(app).expose(
    app, endpoint="/api/metrics", include_in_schema=False
)


@app.get("/api/health", tags=["observabilidad"])
def health(response: Response) -> dict[str, Any]:
    estado: dict[str, Any] = {"status": "ok"}
    try:
        with get_engine().connect() as c:
            c.execute(text("SELECT 1"))
        estado["postgres"] = "ok"
    except Exception:
        estado["postgres"] = "error"
    try:
        get_mongo().command("ping")
        estado["mongo"] = "ok"
    except Exception:
        estado["mongo"] = "error"
    try:
        get_minio().bucket_exists("expedientes")
        estado["minio"] = "ok"
    except Exception:
        estado["minio"] = "error"
    if "error" in estado.values():
        estado["status"] = "degradado"
        response.status_code = 503
    return estado
