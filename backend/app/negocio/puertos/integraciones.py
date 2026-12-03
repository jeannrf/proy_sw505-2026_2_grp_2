"""Puertos (interfaces) de las integraciones externas. Los adaptadores simulados los implementan."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class DatosIdentidad:
    encontrado: bool
    nombres: str | None = None
    apellidos: str | None = None
    razon_social: str | None = None
    estado: str | None = None  # SUNAT: ACTIVO / BAJA
    condicion: str | None = None  # SUNAT: HABIDO / NO_HABIDO
    direccion: str | None = None

    @property
    def valido(self) -> bool:
        if not self.encontrado:
            return False
        if self.razon_social is not None:
            return self.estado == "ACTIVO" and self.condicion == "HABIDO"
        return True


class ConsultaIdentidadPort(Protocol):
    def consultar(self, tipo_documento: str, numero: str) -> DatosIdentidad: ...


@dataclass(frozen=True)
class ResultadoPago:
    aprobado: bool
    codigo_operacion: str | None
    mensaje: str


class PasarelaPagoPort(Protocol):
    def cobrar(self, monto: Decimal, numero_tarjeta: str, referencia: str) -> ResultadoPago: ...


class NotificadorPort(Protocol):
    def notificar(self, destinatario: str, asunto: str, cuerpo: str, id_solicitud: int | None) -> None: ...


class ZonificacionPort(Protocol):
    def consultar(self, id_zona: int, id_actividad: int) -> str: ...
