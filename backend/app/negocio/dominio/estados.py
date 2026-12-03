"""Máquina de estados del expediente (diseño CUS §3). Única fuente de verdad de las transiciones."""

from app.negocio.dominio.enums import EstadoSolicitud as E
from app.negocio.dominio.enums import Etapa
from app.negocio.dominio.errores import TransicionInvalidaError

TRANSICIONES: dict[E, frozenset[E]] = {
    E.BORRADOR: frozenset({E.PRESENTADO}),
    E.PRESENTADO: frozenset({E.EN_EVALUACION, E.OBSERVADO}),
    E.EN_EVALUACION: frozenset({E.EN_INSPECCION, E.PENDIENTE_DECISION, E.OBSERVADO}),
    E.EN_INSPECCION: frozenset({E.PENDIENTE_DECISION, E.OBSERVADO}),
    E.OBSERVADO: frozenset({E.SUBSANADO, E.ABANDONADO}),
    E.SUBSANADO: frozenset({E.PRESENTADO, E.EN_EVALUACION, E.EN_INSPECCION, E.OBSERVADO}),
    E.PENDIENTE_DECISION: frozenset({E.LICENCIA_EMITIDA, E.DENEGADO, E.IMPROCEDENTE}),
    E.LICENCIA_EMITIDA: frozenset(),
    E.DENEGADO: frozenset(),
    E.IMPROCEDENTE: frozenset(),
    E.ABANDONADO: frozenset(),
}

ESTADO_DE_ETAPA: dict[Etapa, E] = {
    Etapa.VERIFICACION: E.PRESENTADO,
    Etapa.EVALUACION: E.EN_EVALUACION,
    Etapa.INSPECCION: E.EN_INSPECCION,
}

ETAPA_DE_ESTADO: dict[E, Etapa] = {v: k for k, v in ESTADO_DE_ETAPA.items()}


class MaquinaEstadosExpediente:
    @staticmethod
    def puede(origen: E | str, destino: E | str) -> bool:
        return E(destino) in TRANSICIONES[E(origen)]

    @classmethod
    def validar(cls, origen: E | str, destino: E | str) -> E:
        if not cls.puede(origen, destino):
            raise TransicionInvalidaError(
                f"No se puede pasar de {origen} a {destino}",
                {"estado_actual": str(origen), "estado_destino": str(destino)},
            )
        return E(destino)

    @staticmethod
    def destino_al_levantar(etapa_observada: Etapa | str) -> E:
        """Al levantar las observaciones, el expediente vuelve a la etapa que lo observó (RN-07)."""
        return ESTADO_DE_ETAPA[Etapa(etapa_observada)]

    @staticmethod
    def etapa_de(estado: E | str) -> Etapa:
        try:
            return ETAPA_DE_ESTADO[E(estado)]
        except KeyError as exc:
            raise TransicionInvalidaError(f"El estado {estado} no admite observaciones") from exc
