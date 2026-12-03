"""Cálculo del nivel de riesgo del establecimiento (RF-204, RN-02).

Patrón Strategy: cada criterio (giro, área, aforo) aporta un nivel y el resultado es el máximo.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from app.negocio.dominio.enums import NivelRiesgo, TipoItse


@dataclass(frozen=True)
class Umbral:
    criterio: str  # "AREA" | "AFORO"
    desde: Decimal
    hasta: Decimal | None  # None = sin tope
    nivel: NivelRiesgo

    def contiene(self, valor: Decimal) -> bool:
        """El límite inferior es inclusivo y el superior exclusivo: [desde, hasta)."""
        return valor >= self.desde and (self.hasta is None or valor < self.hasta)


@dataclass(frozen=True)
class ResultadoRiesgo:
    nivel: NivelRiesgo
    tipo_itse: TipoItse
    detalle: dict[str, str] = field(default_factory=dict)


def tipo_itse_para(nivel: NivelRiesgo) -> TipoItse:
    """BAJO/MEDIO → ITSE posterior; ALTO/MUY_ALTO → ITSE previa (RN-02)."""
    return TipoItse.PREVIA if nivel.requiere_itse_previa else TipoItse.POSTERIOR


def maximo(*niveles: NivelRiesgo) -> NivelRiesgo:
    return max(niveles, key=lambda n: n.orden)


class CalculadoraRiesgo:
    def __init__(self, umbrales: list[Umbral]) -> None:
        self._umbrales = umbrales

    def nivel_por_criterio(self, criterio: str, valor: Decimal) -> NivelRiesgo:
        for umbral in self._umbrales:
            if umbral.criterio == criterio and umbral.contiene(valor):
                return umbral.nivel
        return NivelRiesgo.BAJO

    def calcular(self, riesgo_giro: NivelRiesgo, area_m2: Decimal, aforo: int) -> ResultadoRiesgo:
        if area_m2 <= 0:
            raise ValueError("El área debe ser mayor que cero")
        if aforo < 1:
            raise ValueError("El aforo debe ser al menos 1")
        por_area = self.nivel_por_criterio("AREA", Decimal(area_m2))
        por_aforo = self.nivel_por_criterio("AFORO", Decimal(aforo))
        nivel = maximo(riesgo_giro, por_area, por_aforo)
        return ResultadoRiesgo(
            nivel=nivel,
            tipo_itse=tipo_itse_para(nivel),
            detalle={"giro": riesgo_giro, "area": por_area, "aforo": por_aforo},
        )
