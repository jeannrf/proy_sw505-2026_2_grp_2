"""Pruebas del calendario de días hábiles (RN-06)."""

from datetime import date

import pytest

from app.negocio.dominio.calendario import CalendarioHabil

FERIADOS = [date(2026, 12, 8), date(2026, 12, 9), date(2026, 12, 25)]


@pytest.fixture
def cal() -> CalendarioHabil:
    return CalendarioHabil(FERIADOS)


def test_fin_de_semana_y_feriado_no_son_habiles(cal):
    assert not cal.es_habil(date(2026, 12, 5))  # sábado
    assert not cal.es_habil(date(2026, 12, 6))  # domingo
    assert not cal.es_habil(date(2026, 12, 8))  # feriado
    assert cal.es_habil(date(2026, 12, 3))  # jueves


def test_sumar_salta_fin_de_semana_y_feriados(cal):
    # Jueves 03/12 + 4 hábiles: vie 4, lun 7, (8 y 9 feriados), jue 10, vie 11
    assert cal.sumar_dias_habiles(date(2026, 12, 3), 4) == date(2026, 12, 11)


def test_sumar_cero_dias_devuelve_la_misma_fecha(cal):
    assert cal.sumar_dias_habiles(date(2026, 12, 3), 0) == date(2026, 12, 3)


def test_sumar_desde_viernes(cal):
    assert cal.sumar_dias_habiles(date(2026, 12, 4), 1) == date(2026, 12, 7)


def test_sumar_negativo_lanza_error(cal):
    with pytest.raises(ValueError):
        cal.sumar_dias_habiles(date(2026, 12, 3), -1)


def test_dias_habiles_entre(cal):
    assert cal.dias_habiles_entre(date(2026, 12, 3), date(2026, 12, 11)) == 4
    assert cal.dias_habiles_entre(date(2026, 12, 11), date(2026, 12, 3)) == 0
    assert cal.dias_habiles_entre(date(2026, 12, 3), date(2026, 12, 3)) == 0
