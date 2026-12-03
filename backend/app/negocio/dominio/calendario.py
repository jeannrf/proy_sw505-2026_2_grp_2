"""Calendario de días hábiles (RN-06): excluye sábados, domingos y feriados del catálogo."""

from collections.abc import Iterable
from datetime import date, timedelta


class CalendarioHabil:
    def __init__(self, feriados: Iterable[date] = ()) -> None:
        self._feriados = frozenset(feriados)

    def es_habil(self, dia: date) -> bool:
        return dia.weekday() < 5 and dia not in self._feriados

    def sumar_dias_habiles(self, desde: date, dias: int) -> date:
        """Devuelve la fecha que cae `dias` días hábiles después de `desde` (sin contar `desde`)."""
        if dias < 0:
            raise ValueError("Los días deben ser no negativos")
        actual = desde
        restantes = dias
        while restantes > 0:
            actual += timedelta(days=1)
            if self.es_habil(actual):
                restantes -= 1
        return actual

    def dias_habiles_entre(self, desde: date, hasta: date) -> int:
        """Días hábiles en el intervalo (desde, hasta]. Es 0 si hasta <= desde."""
        if hasta <= desde:
            return 0
        total = 0
        actual = desde
        while actual < hasta:
            actual += timedelta(days=1)
            if self.es_habil(actual):
                total += 1
        return total
