"""Enumeraciones del dominio. Coinciden con los tipos ENUM de PostgreSQL (modelo físico §1.1)."""

from enum import StrEnum


class NivelRiesgo(StrEnum):
    BAJO = "BAJO"
    MEDIO = "MEDIO"
    ALTO = "ALTO"
    MUY_ALTO = "MUY_ALTO"

    @property
    def orden(self) -> int:
        return list(NivelRiesgo).index(self)

    @property
    def requiere_itse_previa(self) -> bool:
        return self in (NivelRiesgo.ALTO, NivelRiesgo.MUY_ALTO)


class TipoItse(StrEnum):
    PREVIA = "PREVIA"
    POSTERIOR = "POSTERIOR"


class TipoPersona(StrEnum):
    NATURAL = "NATURAL"
    JURIDICA = "JURIDICA"


class EstadoSolicitud(StrEnum):
    BORRADOR = "BORRADOR"
    PRESENTADO = "PRESENTADO"
    EN_EVALUACION = "EN_EVALUACION"
    EN_INSPECCION = "EN_INSPECCION"
    PENDIENTE_DECISION = "PENDIENTE_DECISION"
    OBSERVADO = "OBSERVADO"
    SUBSANADO = "SUBSANADO"
    LICENCIA_EMITIDA = "LICENCIA_EMITIDA"
    DENEGADO = "DENEGADO"
    IMPROCEDENTE = "IMPROCEDENTE"
    ABANDONADO = "ABANDONADO"


ESTADOS_FINALES = frozenset(
    {
        EstadoSolicitud.LICENCIA_EMITIDA,
        EstadoSolicitud.DENEGADO,
        EstadoSolicitud.IMPROCEDENTE,
        EstadoSolicitud.ABANDONADO,
    }
)

# Estados en los que corre el plazo legal de evaluación (RN-06)
ESTADOS_CON_PLAZO = frozenset(
    {
        EstadoSolicitud.PRESENTADO,
        EstadoSolicitud.EN_EVALUACION,
        EstadoSolicitud.EN_INSPECCION,
        EstadoSolicitud.PENDIENTE_DECISION,
    }
)


class Etapa(StrEnum):
    VERIFICACION = "VERIFICACION"
    EVALUACION = "EVALUACION"
    INSPECCION = "INSPECCION"


class EstadoRequisito(StrEnum):
    PENDIENTE = "PENDIENTE"
    ADJUNTADO = "ADJUNTADO"
    CONFORME = "CONFORME"
    OBSERVADO = "OBSERVADO"


class ResultadoZonificacion(StrEnum):
    COMPATIBLE = "COMPATIBLE"
    NO_COMPATIBLE = "NO_COMPATIBLE"
    NO_REGISTRADO = "NO_REGISTRADO"


class ResultadoInspeccion(StrEnum):
    FAVORABLE = "FAVORABLE"
    DESFAVORABLE = "DESFAVORABLE"


class ResultadoDecision(StrEnum):
    APROBADA = "APROBADA"
    DENEGADA = "DENEGADA"
    IMPROCEDENTE = "IMPROCEDENTE"


class CondicionEspecial(StrEnum):
    NINGUNA = "NINGUNA"
    PATRIMONIO = "PATRIMONIO"
    AUT_SECTORIAL = "AUT_SECTORIAL"
    TITULO_PROF = "TITULO_PROF"


class Rol(StrEnum):
    SOLICITANTE = "SOLICITANTE"
    MESA_PARTES = "MESA_PARTES"
    EVALUADOR = "EVALUADOR"
    INSPECTOR = "INSPECTOR"
    JEFE = "JEFE"
    ADMIN = "ADMIN"


ROLES_INTERNOS = frozenset({Rol.MESA_PARTES, Rol.EVALUADOR, Rol.INSPECTOR, Rol.JEFE, Rol.ADMIN})
