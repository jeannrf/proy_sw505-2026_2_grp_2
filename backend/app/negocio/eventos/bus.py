"""Bus de eventos de dominio en memoria (patrón Observer).

Los casos de uso publican `ExpedienteCambioEstado`; la bitácora y el notificador se suscriben
sin que el caso de uso los conozca.
"""

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExpedienteCambioEstado:
    id_solicitud: int
    codigo_expediente: str | None
    estado_anterior: str | None
    estado_nuevo: str
    id_usuario: int | None
    rol: str | None
    correo_solicitante: str
    detalle: dict[str, Any] = field(default_factory=dict)


Manejador = Callable[[Any], None]


class BusEventos:
    def __init__(self) -> None:
        self._suscriptores: dict[type, list[Manejador]] = defaultdict(list)

    def suscribir(self, tipo_evento: type, manejador: Manejador) -> None:
        self._suscriptores[tipo_evento].append(manejador)

    def publicar(self, evento: object) -> None:
        for manejador in self._suscriptores[type(evento)]:
            try:
                manejador(evento)
            except Exception:
                # Un consumidor que falla no debe deshacer la operación ya confirmada
                log.exception("Fallo un consumidor de %s", type(evento).__name__)


bus = BusEventos()
