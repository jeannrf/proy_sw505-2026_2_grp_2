"""CUS-20 Controlar plazos y abandono (RN-06, RN-07). Lo ejecuta el planificador cada día a las 00:30."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.integracion.simulados import notificador
from app.negocio.casos_uso.comun import calendario, cambiar_estado, confirmar, hoy
from app.negocio.dominio.enums import ESTADOS_CON_PLAZO, EstadoSolicitud

log = logging.getLogger(__name__)
CORREO_JEFE = "jefe@simulif.pe"


def controlar_plazos(db: Session) -> dict[str, int]:
    resultado = {"abandonados": 0, "alertas": 0, "silencio_positivo": 0}
    dia = hoy()

    # 1) OBSERVADO con plazo de subsanación vencido → ABANDONADO
    vencidos = (
        db.scalars(
            select(m.Solicitud).where(
                m.Solicitud.estado == EstadoSolicitud.OBSERVADO, m.Solicitud.fecha_limite_subsanacion < dia
            )
        )
        .unique()
        .all()
    )
    for sol in vencidos:
        evento = cambiar_estado(sol, EstadoSolicitud.ABANDONADO, None, {"motivo": "Plazo de subsanación vencido"})
        confirmar(db, evento)
        resultado["abandonados"] += 1

    # 2) y 3) Expedientes con plazo legal corriendo
    manana = calendario(db).sumar_dias_habiles(dia, 1)
    en_plazo = (
        db.scalars(
            select(m.Solicitud).where(
                m.Solicitud.estado.in_([e.value for e in ESTADOS_CON_PLAZO]),
                m.Solicitud.fecha_limite_evaluacion.is_not(None),
            )
        )
        .unique()
        .all()
    )
    for sol in en_plazo:
        assert sol.fecha_limite_evaluacion is not None
        if sol.fecha_limite_evaluacion < dia and not sol.silencio_positivo_aplicable:
            sol.silencio_positivo_aplicable = True
            confirmar(db)
            notificador.notificar(
                CORREO_JEFE,
                f"Silencio positivo: {sol.codigo_expediente}",
                "Venció el plazo legal sin decisión.",
                sol.id_solicitud,
            )
            resultado["silencio_positivo"] += 1
        elif dia <= sol.fecha_limite_evaluacion <= manana:
            notificador.notificar(
                CORREO_JEFE,
                f"Por vencer: {sol.codigo_expediente}",
                f"El plazo de evaluación vence el {sol.fecha_limite_evaluacion:%d/%m/%Y}.",
                sol.id_solicitud,
            )
            resultado["alertas"] += 1
    log.info("Control de plazos ejecutado", extra={"extra": resultado})
    return resultado
