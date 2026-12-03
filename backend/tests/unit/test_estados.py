"""Pruebas de la máquina de estados del expediente."""

import pytest

from app.negocio.dominio.enums import EstadoSolicitud as E
from app.negocio.dominio.enums import Etapa
from app.negocio.dominio.errores import TransicionInvalidaError
from app.negocio.dominio.estados import TRANSICIONES
from app.negocio.dominio.estados import MaquinaEstadosExpediente as M

VALIDAS = [
    (E.BORRADOR, E.PRESENTADO),
    (E.PRESENTADO, E.EN_EVALUACION),
    (E.PRESENTADO, E.OBSERVADO),
    (E.EN_EVALUACION, E.EN_INSPECCION),
    (E.EN_EVALUACION, E.PENDIENTE_DECISION),
    (E.EN_EVALUACION, E.OBSERVADO),
    (E.EN_INSPECCION, E.PENDIENTE_DECISION),
    (E.EN_INSPECCION, E.OBSERVADO),
    (E.OBSERVADO, E.SUBSANADO),
    (E.OBSERVADO, E.ABANDONADO),
    (E.SUBSANADO, E.PRESENTADO),
    (E.SUBSANADO, E.EN_EVALUACION),
    (E.SUBSANADO, E.EN_INSPECCION),
    (E.SUBSANADO, E.OBSERVADO),
    (E.PENDIENTE_DECISION, E.LICENCIA_EMITIDA),
    (E.PENDIENTE_DECISION, E.DENEGADO),
    (E.PENDIENTE_DECISION, E.IMPROCEDENTE),
]


@pytest.mark.parametrize(("origen", "destino"), VALIDAS)
def test_transiciones_validas(origen, destino):
    assert M.validar(origen, destino) == destino


def test_todas_las_demas_transiciones_son_invalidas():
    validas = set(VALIDAS)
    for origen in E:
        for destino in E:
            if (origen, destino) not in validas:
                assert not M.puede(origen, destino), f"{origen}->{destino} no debería permitirse"


@pytest.mark.parametrize("final", [E.LICENCIA_EMITIDA, E.DENEGADO, E.IMPROCEDENTE, E.ABANDONADO])
def test_estados_finales_no_tienen_salida(final):
    assert TRANSICIONES[final] == frozenset()


def test_transicion_invalida_lanza_error_con_detalle():
    with pytest.raises(TransicionInvalidaError) as exc:
        M.validar(E.BORRADOR, E.LICENCIA_EMITIDA)
    assert exc.value.http_status == 409
    assert exc.value.detalle["estado_actual"] == "BORRADOR"


def test_acepta_cadenas():
    assert M.validar("PRESENTADO", "EN_EVALUACION") == E.EN_EVALUACION


@pytest.mark.parametrize(
    ("etapa", "destino"),
    [(Etapa.VERIFICACION, E.PRESENTADO), (Etapa.EVALUACION, E.EN_EVALUACION), (Etapa.INSPECCION, E.EN_INSPECCION)],
)
def test_al_levantar_vuelve_a_la_etapa_que_observo(etapa, destino):
    assert M.destino_al_levantar(etapa) == destino


def test_etapa_de_estado():
    assert M.etapa_de(E.EN_EVALUACION) == Etapa.EVALUACION


def test_etapa_de_estado_sin_etapa_lanza_error():
    with pytest.raises(TransicionInvalidaError):
        M.etapa_de(E.BORRADOR)
