"""Resolución de requisitos exigibles (RF-302, RN-04).

Depende del procedimiento (las reglas ya vienen filtradas por procedimiento), del tipo de persona,
del nivel de riesgo y de las condiciones especiales del local.
"""

from dataclasses import dataclass

from app.negocio.dominio.enums import CondicionEspecial, NivelRiesgo, TipoPersona


@dataclass(frozen=True)
class ReglaRequisito:
    id_requisito: int
    codigo: str
    descripcion: str
    obligatorio: bool
    aplica_tipo_persona: str  # NATURAL | JURIDICA | AMBAS
    aplica_riesgos: frozenset[NivelRiesgo]
    condicion_especial: CondicionEspecial


def condiciones_del_local(
    es_patrimonio: bool, requiere_aut_sectorial: bool, requiere_titulo: bool
) -> set[CondicionEspecial]:
    condiciones = {CondicionEspecial.NINGUNA}
    if es_patrimonio:
        condiciones.add(CondicionEspecial.PATRIMONIO)
    if requiere_aut_sectorial:
        condiciones.add(CondicionEspecial.AUT_SECTORIAL)
    if requiere_titulo:
        condiciones.add(CondicionEspecial.TITULO_PROF)
    return condiciones


class ResolutorRequisitos:
    def __init__(self, reglas: list[ReglaRequisito]) -> None:
        self._reglas = reglas

    def resolver(
        self,
        tipo_persona: TipoPersona | str,
        nivel: NivelRiesgo | str,
        condiciones: set[CondicionEspecial],
    ) -> list[ReglaRequisito]:
        persona = TipoPersona(tipo_persona)
        riesgo = NivelRiesgo(nivel)
        return [
            r
            for r in self._reglas
            if r.aplica_tipo_persona in ("AMBAS", persona)
            and riesgo in r.aplica_riesgos
            and r.condicion_especial in condiciones
        ]
