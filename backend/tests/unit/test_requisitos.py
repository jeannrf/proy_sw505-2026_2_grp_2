"""Pruebas del ResolutorRequisitos (RN-04) con las reglas semilla."""

import pytest

from app.negocio.dominio.enums import CondicionEspecial as C
from app.negocio.dominio.enums import NivelRiesgo as N
from app.negocio.dominio.requisitos import ReglaRequisito, ResolutorRequisitos, condiciones_del_local

TODOS = frozenset(N)
BM = frozenset({N.BAJO, N.MEDIO})
AMA = frozenset({N.ALTO, N.MUY_ALTO})


def regla(i, codigo, persona="AMBAS", riesgos=TODOS, cond=C.NINGUNA, obligatorio=True):
    return ReglaRequisito(i, codigo, codigo, obligatorio, persona, riesgos, cond)


REGLAS = [
    regla(1, "DJ_SOLICITUD"),
    regla(2, "VIGENCIA_PODER", persona="JURIDICA"),
    regla(3, "DJ_SEGURIDAD", riesgos=BM),
    regla(4, "PLANO_UBICACION", riesgos=AMA),
    regla(5, "PLANO_ELECTRICO", riesgos=AMA),
    regla(6, "PLAN_SEGURIDAD", riesgos=AMA),
    regla(7, "CERT_POZO_TIERRA", riesgos=AMA),
    regla(8, "TITULO_PROF", cond=C.TITULO_PROF),
    regla(9, "AUT_SECTORIAL", cond=C.AUT_SECTORIAL),
    regla(10, "AUT_CULTURA", cond=C.PATRIMONIO),
    regla(11, "FOTOS_LOCAL", obligatorio=False),
]


@pytest.fixture
def resolutor():
    return ResolutorRequisitos(REGLAS)


def codigos(reglas):
    return {r.codigo for r in reglas}


def test_persona_natural_riesgo_bajo(resolutor):
    r = resolutor.resolver("NATURAL", N.BAJO, {C.NINGUNA})
    assert codigos(r) == {"DJ_SOLICITUD", "DJ_SEGURIDAD", "FOTOS_LOCAL"}


def test_persona_juridica_pide_vigencia_de_poder(resolutor):
    r = resolutor.resolver("JURIDICA", N.MEDIO, {C.NINGUNA})
    assert "VIGENCIA_PODER" in codigos(r)


def test_riesgo_alto_pide_requisitos_de_itse_previa(resolutor):
    r = codigos(resolutor.resolver("NATURAL", N.ALTO, {C.NINGUNA}))
    assert {"PLANO_UBICACION", "PLANO_ELECTRICO", "PLAN_SEGURIDAD", "CERT_POZO_TIERRA"} <= r
    assert "DJ_SEGURIDAD" not in r


def test_condiciones_especiales(resolutor):
    conds = condiciones_del_local(es_patrimonio=True, requiere_aut_sectorial=True, requiere_titulo=True)
    r = codigos(resolutor.resolver("NATURAL", N.MEDIO, conds))
    assert {"TITULO_PROF", "AUT_SECTORIAL", "AUT_CULTURA"} <= r


def test_condiciones_del_local_sin_condiciones():
    assert condiciones_del_local(False, False, False) == {C.NINGUNA}
