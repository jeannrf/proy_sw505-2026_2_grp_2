"""CUS-03 Registrar establecimiento con cálculo de riesgo (RF-201 a RF-204)."""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.negocio.casos_uso.comun import calculadora_riesgo, confirmar, parametro
from app.negocio.dominio.enums import NivelRiesgo
from app.negocio.dominio.errores import NoEncontradoError, ValidacionError
from app.negocio.dominio.riesgo import ResultadoRiesgo
from app.seguridad.auth import UsuarioActual


def _actividad_activa(db: Session, id_actividad: int) -> m.ActividadEconomica:
    act = db.get(m.ActividadEconomica, id_actividad)
    if act is None or not act.activo:
        raise ValidacionError("El giro no existe o está inactivo")
    return act


def calcular_riesgo(db: Session, id_actividad: int, area_m2: Decimal, aforo: int) -> ResultadoRiesgo:
    act = _actividad_activa(db, id_actividad)
    try:
        return calculadora_riesgo(db).calcular(NivelRiesgo(act.riesgo_base), area_m2, aforo)
    except ValueError as exc:
        raise ValidacionError(str(exc)) from exc


@dataclass
class DatosEstablecimiento:
    nombre_comercial: str
    direccion: str
    id_zona: int
    id_actividad: int
    area_m2: Decimal
    aforo: int
    numero_pisos: int
    tiene_sotano: bool = False
    es_patrimonio_cultural: bool = False
    referencia: str | None = None
    codigo_catastral: str | None = None


def registrar_establecimiento(db: Session, usuario: UsuarioActual, datos: DatosEstablecimiento) -> m.Establecimiento:
    if usuario.id_solicitante is None:
        raise ValidacionError("Solo un solicitante puede registrar establecimientos")
    zona = db.get(m.Zona, datos.id_zona)
    if zona is None:
        raise ValidacionError("La zona no existe en el catálogo")
    if zona.ubigeo != parametro(db, "UBIGEO_MUNICIPALIDAD", zona.ubigeo):
        raise ValidacionError("El predio no pertenece al distrito de la municipalidad")
    if not (0 < datos.area_m2 <= 50000):
        raise ValidacionError("El área debe ser mayor que 0 y como máximo 50 000 m²")
    if datos.aforo < 1 or datos.numero_pisos < 1:
        raise ValidacionError("El aforo y el número de pisos deben ser al menos 1")
    riesgo = calcular_riesgo(db, datos.id_actividad, datos.area_m2, datos.aforo)
    est = m.Establecimiento(
        id_solicitante=usuario.id_solicitante,
        ubigeo=zona.ubigeo,
        nivel_riesgo_calculado=riesgo.nivel,
        **datos.__dict__,
    )
    db.add(est)
    confirmar(db)
    return est


def listar_establecimientos(db: Session, usuario: UsuarioActual) -> list[m.Establecimiento]:
    return list(
        db.scalars(
            select(m.Establecimiento)
            .where(m.Establecimiento.id_solicitante == usuario.id_solicitante)
            .order_by(m.Establecimiento.id_establecimiento.desc())
        ).all()
    )


def obtener_establecimiento(db: Session, usuario: UsuarioActual, id_est: int) -> m.Establecimiento:
    est = db.get(m.Establecimiento, id_est)
    if est is None or est.id_solicitante != usuario.id_solicitante:
        raise NoEncontradoError("Establecimiento no encontrado")
    return est
