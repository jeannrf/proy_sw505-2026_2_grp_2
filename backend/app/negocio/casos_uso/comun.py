"""Utilidades compartidas por los casos de uso: parámetros, calendario, transiciones y confirmación."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.config import ZONA_HORARIA
from app.datos import modelos as m
from app.negocio.dominio.calendario import CalendarioHabil
from app.negocio.dominio.enums import EstadoSolicitud, NivelRiesgo, Rol
from app.negocio.dominio.errores import ConflictoError, NoEncontradoError
from app.negocio.dominio.estados import MaquinaEstadosExpediente
from app.negocio.dominio.riesgo import CalculadoraRiesgo, Umbral
from app.negocio.eventos.bus import ExpedienteCambioEstado, bus
from app.seguridad.auth import UsuarioActual


def ahora() -> datetime:
    return datetime.now(ZONA_HORARIA)


def hoy() -> date:
    return ahora().date()


def fin_del_dia(dia: date) -> datetime:
    return datetime.combine(dia, time(23, 59, 59), tzinfo=ZONA_HORARIA)


def parametro(db: Session, clave: str, defecto: str) -> str:
    valor = db.scalar(select(m.Parametro.valor).where(m.Parametro.clave == clave))
    return valor if valor is not None else defecto


def parametro_int(db: Session, clave: str, defecto: int) -> int:
    return int(parametro(db, clave, str(defecto)))


def calendario(db: Session) -> CalendarioHabil:
    return CalendarioHabil(db.scalars(select(m.Feriado.fecha)).all())


def calculadora_riesgo(db: Session) -> CalculadoraRiesgo:
    umbrales = [
        Umbral(
            u.criterio,
            Decimal(u.valor_desde),
            None if u.valor_hasta is None else Decimal(u.valor_hasta),
            NivelRiesgo(u.nivel),
        )
        for u in db.scalars(select(m.UmbralRiesgo)).all()
    ]
    return CalculadoraRiesgo(umbrales)


def plazo_evaluacion(db: Session, nivel: str) -> int:
    if NivelRiesgo(nivel).requiere_itse_previa:
        return parametro_int(db, "PLAZO_EVAL_ALTO_MUY_ALTO", 10)
    return parametro_int(db, "PLAZO_EVAL_BAJO_MEDIO", 4)


def siguiente_correlativo(db: Session, secuencia: str, prefijo: str) -> str:
    if secuencia not in ("seq_expediente", "seq_licencia"):
        raise ValueError("Secuencia no permitida")
    numero = db.scalar(text(f"SELECT nextval('{secuencia}')"))  # noqa: S608 - nombre validado arriba
    return f"{prefijo}-{hoy().year}-{int(numero):06d}"


def obtener_solicitud(db: Session, id_solicitud: int, usuario: UsuarioActual | None = None) -> m.Solicitud:
    sol = db.get(m.Solicitud, id_solicitud)
    if sol is None:
        raise NoEncontradoError("Expediente no encontrado")
    if usuario is not None and not usuario.tiene(*[r for r in Rol if r != Rol.SOLICITANTE]):
        # Un solicitante solo ve sus propios expedientes (verificación de propiedad)
        if sol.id_solicitante != usuario.id_solicitante:
            raise NoEncontradoError("Expediente no encontrado")
    return sol


def cambiar_estado(
    sol: m.Solicitud,
    destino: EstadoSolicitud,
    usuario: UsuarioActual | None,
    detalle: dict[str, Any] | None = None,
) -> ExpedienteCambioEstado:
    """Valida la transición con la máquina de estados y devuelve el evento a publicar tras el commit."""
    anterior = sol.estado
    MaquinaEstadosExpediente.validar(anterior, destino)
    sol.estado = destino
    return ExpedienteCambioEstado(
        id_solicitud=sol.id_solicitud,
        codigo_expediente=sol.codigo_expediente,
        estado_anterior=anterior,
        estado_nuevo=destino,
        id_usuario=usuario.id_usuario if usuario else None,
        rol=usuario.rol_principal if usuario else "SISTEMA",
        correo_solicitante=sol.solicitante.correo,
        detalle=detalle or {},
    )


def confirmar(db: Session, *eventos: ExpedienteCambioEstado) -> None:
    """Confirma la unidad de trabajo y, solo si tuvo éxito, publica los eventos de dominio."""
    try:
        db.commit()
    except StaleDataError as exc:
        db.rollback()
        raise ConflictoError("Otro usuario modificó el expediente. Recargue e intente de nuevo.") from exc
    except IntegrityError as exc:
        db.rollback()
        raise ConflictoError("La operación viola una regla de integridad", {"bd": str(exc.orig)[:200]}) from exc
    for evento in eventos:
        bus.publicar(evento)
