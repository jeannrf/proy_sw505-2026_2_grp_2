"""Pruebas de CalculadoraRiesgo con análisis de valores límite (BVA) sobre los umbrales semilla."""

from decimal import Decimal

import pytest

from app.negocio.dominio.enums import NivelRiesgo as N
from app.negocio.dominio.enums import TipoItse
from app.negocio.dominio.riesgo import CalculadoraRiesgo, Umbral, tipo_itse_para

UMBRALES = [
    Umbral("AREA", Decimal(0), Decimal(100), N.BAJO),
    Umbral("AREA", Decimal(100), Decimal(500), N.MEDIO),
    Umbral("AREA", Decimal(500), Decimal(1500), N.ALTO),
    Umbral("AREA", Decimal(1500), None, N.MUY_ALTO),
    Umbral("AFORO", Decimal(0), Decimal(50), N.BAJO),
    Umbral("AFORO", Decimal(50), Decimal(200), N.MEDIO),
    Umbral("AFORO", Decimal(200), Decimal(1000), N.ALTO),
    Umbral("AFORO", Decimal(1000), None, N.MUY_ALTO),
]


@pytest.fixture
def calc() -> CalculadoraRiesgo:
    return CalculadoraRiesgo(UMBRALES)


@pytest.mark.parametrize(
    ("area", "esperado"),
    [
        ("0.01", N.BAJO),
        ("99.99", N.BAJO),
        ("100", N.MEDIO),
        ("499.99", N.MEDIO),
        ("500", N.ALTO),
        ("1499.99", N.ALTO),
        ("1500", N.MUY_ALTO),
        ("50000", N.MUY_ALTO),
    ],
)
def test_nivel_por_area_en_limites(calc, area, esperado):
    assert calc.nivel_por_criterio("AREA", Decimal(area)) == esperado


@pytest.mark.parametrize(
    ("aforo", "esperado"),
    [(1, N.BAJO), (49, N.BAJO), (50, N.MEDIO), (199, N.MEDIO), (200, N.ALTO), (999, N.ALTO), (1000, N.MUY_ALTO)],
)
def test_nivel_por_aforo_en_limites(calc, aforo, esperado):
    assert calc.nivel_por_criterio("AFORO", Decimal(aforo)) == esperado


def test_resultado_es_el_maximo_de_los_tres_criterios(calc):
    # Arrange: giro BAJO, área MEDIO, aforo ALTO
    # Act
    r = calc.calcular(N.BAJO, Decimal("120"), 250)
    # Assert
    assert r.nivel == N.ALTO
    assert r.tipo_itse == TipoItse.PREVIA
    assert r.detalle == {"giro": N.BAJO, "area": N.MEDIO, "aforo": N.ALTO}


def test_riesgo_del_giro_domina_si_es_mayor(calc):
    r = calc.calcular(N.MUY_ALTO, Decimal("20"), 5)
    assert r.nivel == N.MUY_ALTO


def test_local_pequeno_de_giro_bajo_es_bajo_con_itse_posterior(calc):
    r = calc.calcular(N.BAJO, Decimal("40"), 10)
    assert r.nivel == N.BAJO
    assert r.tipo_itse == TipoItse.POSTERIOR


@pytest.mark.parametrize(("area", "aforo"), [(Decimal(0), 10), (Decimal(-5), 10), (Decimal(10), 0)])
def test_valores_invalidos_lanzan_error(calc, area, aforo):
    with pytest.raises(ValueError):
        calc.calcular(N.BAJO, area, aforo)


def test_sin_umbral_aplicable_devuelve_bajo():
    assert CalculadoraRiesgo([]).nivel_por_criterio("AREA", Decimal(10)) == N.BAJO


@pytest.mark.parametrize(
    ("nivel", "itse"),
    [
        (N.BAJO, TipoItse.POSTERIOR),
        (N.MEDIO, TipoItse.POSTERIOR),
        (N.ALTO, TipoItse.PREVIA),
        (N.MUY_ALTO, TipoItse.PREVIA),
    ],
)
def test_tipo_itse_por_nivel(nivel, itse):
    assert tipo_itse_para(nivel) == itse
