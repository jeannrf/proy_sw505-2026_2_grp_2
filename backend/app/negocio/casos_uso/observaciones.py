"""CUS-11 Registrar y revisar observaciones y CUS-12 Subsanar observaciones (RN-07, RN-06)."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from sqlalchemy.orm import Session

from app.config import ZONA_HORARIA
from app.datos import modelos as m
from app.datos.mongo import get_mongo
from app.negocio.casos_uso.comun import (
    ahora,
    calendario,
    cambiar_estado,
    confirmar,
    fin_del_dia,
    hoy,
    obtener_solicitud,
    parametro_int,
)
from app.negocio.dominio.enums import EstadoSolicitud, Etapa, Rol
from app.negocio.dominio.errores import ProhibidoError, ReglaNegocioError, ValidacionError
from app.negocio.dominio.estados import MaquinaEstadosExpediente
from app.negocio.eventos.bus import ExpedienteCambioEstado
from app.seguridad.auth import UsuarioActual

ROL_DE_ETAPA = {Etapa.VERIFICACION: Rol.MESA_PARTES, Etapa.EVALUACION: Rol.EVALUADOR, Etapa.INSPECCION: Rol.INSPECTOR}
ABIERTAS = ["ABIERTA", "REITERADA"]


@dataclass
class NuevaObservacion:
    texto: str
    codigo_requisito: str | None = None


def _oid(valor: str) -> ObjectId:
    try:
        return ObjectId(valor)
    except (InvalidId, TypeError) as exc:
        raise ValidacionError("Identificador de observación inválido") from exc


def listar_observaciones(id_solicitud: int) -> list[dict[str, Any]]:
    return list(get_mongo().observaciones.find({"id_solicitud": id_solicitud}).sort("creado_en", 1))


def observar(
    db: Session, sol: m.Solicitud, etapa: Etapa, items: list[NuevaObservacion], usuario: UsuarioActual
) -> tuple[ExpedienteCambioEstado, list[dict[str, Any]]]:
    """Pasa el expediente a OBSERVADO y prepara los documentos de observación (sin commit)."""
    if not items:
        raise ValidacionError("Registre al menos una observación")
    for item in items:
        if len(item.texto.strip()) < 5:
            raise ValidacionError("Cada observación debe tener al menos 5 caracteres")
    limite = calendario(db).sumar_dias_habiles(hoy(), parametro_int(db, "PLAZO_SUBSANACION", 2))
    sol.fecha_limite_subsanacion = limite
    sol.etapa_observada = etapa
    evento = cambiar_estado(
        sol,
        EstadoSolicitud.OBSERVADO,
        usuario,
        {"etapa": etapa, "observaciones": len(items), "plazo": limite.isoformat()},
    )
    docs: list[dict[str, Any]] = [
        {
            "id_solicitud": sol.id_solicitud,
            "codigo_expediente": sol.codigo_expediente or "",
            "etapa": etapa.value,
            "codigo_requisito": item.codigo_requisito,
            "texto": item.texto.strip(),
            "estado": "ABIERTA",
            "plazo_limite": fin_del_dia(limite),
            "creado_por": usuario.id_usuario,
            "creado_en": ahora(),
            "respuestas": [],
            "revision": None,
        }
        for item in items
    ]
    return evento, docs


def registrar_observaciones(
    db: Session, usuario: UsuarioActual, id_solicitud: int, items: list[NuevaObservacion]
) -> None:
    """Observación manual del funcionario que tiene el expediente en su etapa (p. ej. el evaluador)."""
    sol = obtener_solicitud(db, id_solicitud)
    etapa = MaquinaEstadosExpediente.etapa_de(sol.estado)
    if not usuario.tiene(ROL_DE_ETAPA[etapa]):
        raise ProhibidoError("El expediente no está en una etapa a su cargo")
    evento, docs = observar(db, sol, etapa, items, usuario)
    confirmar(db, evento)
    get_mongo().observaciones.insert_many(docs)


@dataclass
class RespuestaObservacion:
    id_observacion: str
    texto: str
    ids_documento: list[int]


def subsanar(db: Session, usuario: UsuarioActual, id_solicitud: int, respuestas: list[RespuestaObservacion]) -> None:
    sol = obtener_solicitud(db, id_solicitud, usuario)
    if sol.estado != EstadoSolicitud.OBSERVADO:
        raise ReglaNegocioError("El expediente no tiene observaciones pendientes")
    if sol.fecha_limite_subsanacion and hoy() > sol.fecha_limite_subsanacion:
        raise ReglaNegocioError("El plazo de subsanación venció")
    col = get_mongo().observaciones
    abiertas = {str(o["_id"]) for o in col.find({"id_solicitud": sol.id_solicitud, "estado": {"$in": ABIERTAS}})}
    recibidas = {r.id_observacion for r in respuestas if r.texto.strip()}
    if abiertas - recibidas:
        raise ValidacionError(
            "Debe responder todas las observaciones abiertas", {"faltan": sorted(abiertas - recibidas)}
        )
    docs_validos = {d.id_documento for d in sol.documentos if d.tipo == "SUBSANACION"}
    for r in respuestas:
        if not set(r.ids_documento) <= docs_validos:
            raise ValidacionError("Algún documento adjunto no pertenece a la subsanación de este expediente")
    evento = cambiar_estado(sol, EstadoSolicitud.SUBSANADO, usuario, {"respuestas": len(respuestas)})
    confirmar(db, evento)
    for r in respuestas:
        if r.id_observacion in abiertas:
            col.update_one(
                {"_id": _oid(r.id_observacion)},
                {
                    "$set": {"estado": "RESPONDIDA"},
                    "$push": {
                        "respuestas": {"texto": r.texto.strip(), "ids_documento": r.ids_documento, "fecha": ahora()}
                    },
                },
            )


@dataclass
class RevisionObservacion:
    id_observacion: str
    levantada: bool
    comentario: str | None = None


def revisar_subsanacion(
    db: Session, usuario: UsuarioActual, id_solicitud: int, revisiones: list[RevisionObservacion]
) -> str:
    sol = obtener_solicitud(db, id_solicitud)
    if sol.estado != EstadoSolicitud.SUBSANADO or sol.etapa_observada is None:
        raise ReglaNegocioError("El expediente no está SUBSANADO")
    etapa = Etapa(sol.etapa_observada)
    if not usuario.tiene(ROL_DE_ETAPA[etapa]):
        raise ProhibidoError("La revisión corresponde al área que observó el expediente")
    col = get_mongo().observaciones
    respondidas = list(col.find({"id_solicitud": sol.id_solicitud, "estado": "RESPONDIDA"}))
    por_id = {r.id_observacion: r for r in revisiones}
    faltan = [str(o["_id"]) for o in respondidas if str(o["_id"]) not in por_id]
    if faltan:
        raise ValidacionError("Revise todas las observaciones respondidas", {"faltan": faltan})

    reiteradas = [o for o in respondidas if not por_id[str(o["_id"])].levantada]
    if reiteradas:
        limite = calendario(db).sumar_dias_habiles(hoy(), parametro_int(db, "PLAZO_SUBSANACION", 2))
        sol.fecha_limite_subsanacion = limite
        evento = cambiar_estado(sol, EstadoSolicitud.OBSERVADO, usuario, {"reiteradas": len(reiteradas)})
        nuevo_plazo: datetime | None = fin_del_dia(limite)
    else:
        # RN-06: el plazo de evaluación se suspendió mientras estuvo observado; se extiende lo suspendido
        inicio = min((o["creado_en"] for o in respondidas), default=ahora())
        cal = calendario(db)
        suspendidos = cal.dias_habiles_entre(inicio.astimezone(ZONA_HORARIA).date(), hoy())
        if sol.fecha_limite_evaluacion and suspendidos:
            sol.fecha_limite_evaluacion = cal.sumar_dias_habiles(sol.fecha_limite_evaluacion, suspendidos)
        sol.dias_suspendidos += suspendidos
        destino = MaquinaEstadosExpediente.destino_al_levantar(etapa)
        sol.etapa_observada = None
        sol.fecha_limite_subsanacion = None
        evento = cambiar_estado(sol, destino, usuario, {"dias_suspendidos": suspendidos})
        nuevo_plazo = None
    confirmar(db, evento)

    for o in respondidas:
        rev = por_id[str(o["_id"])]
        cambios: dict[str, Any] = {
            "estado": "LEVANTADA" if rev.levantada else "REITERADA",
            "revision": {"por": usuario.id_usuario, "fecha": ahora(), "comentario": rev.comentario},
        }
        if nuevo_plazo is not None and not rev.levantada:
            cambios["plazo_limite"] = nuevo_plazo
        col.update_one({"_id": o["_id"]}, {"$set": cambios})
    return sol.estado
