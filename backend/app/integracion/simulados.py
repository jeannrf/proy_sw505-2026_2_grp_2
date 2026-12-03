"""Adaptadores simulados de RENIEC, SUNAT, pasarela de pago y correo (alcance del MVP)."""

import hashlib
import logging
import secrets
import smtplib
from decimal import Decimal
from email.message import EmailMessage

from app.config import get_settings
from app.datos.mongo import get_mongo
from app.negocio.puertos.integraciones import DatosIdentidad, ResultadoPago
from app.observabilidad.auditoria import ahora

log = logging.getLogger(__name__)

NOMBRES = ["Ana", "Luis", "María", "José", "Rosa", "Carlos", "Lucía", "Jorge", "Elena", "Pedro"]
APELLIDOS = ["Quispe", "Flores", "Rojas", "García", "Huamán", "Torres", "Mendoza", "Vargas", "Castillo"]
EMPRESAS = ["Inversiones", "Comercial", "Servicios", "Distribuidora", "Corporación"]
SUFIJOS = ["del Sur", "Andina", "Lima Norte", "Pacífico", "San Isidro"]


def _semilla(numero: str) -> int:
    return int(hashlib.sha256(numero.encode()).hexdigest(), 16)


class IdentidadSimulada:
    """RENIEC (DNI) y SUNAT (RUC) simulados y deterministas.

    Reglas de prueba:
    - DNI que termina en 000 → no encontrado.
    - RUC que termina en 0 → contribuyente con BAJA; que termina en 9 → NO HABIDO.
    """

    def consultar(self, tipo_documento: str, numero: str) -> DatosIdentidad:
        s = _semilla(numero)
        if tipo_documento == "DNI":
            if len(numero) != 8 or not numero.isdigit() or numero.endswith("000"):
                return DatosIdentidad(encontrado=False)
            return DatosIdentidad(
                encontrado=True,
                nombres=NOMBRES[s % len(NOMBRES)],
                apellidos=f"{APELLIDOS[s % len(APELLIDOS)]} {APELLIDOS[(s // 7) % len(APELLIDOS)]}",
            )
        if len(numero) != 11 or not numero.isdigit() or numero[:2] not in ("10", "20"):
            return DatosIdentidad(encontrado=False)
        return DatosIdentidad(
            encontrado=True,
            razon_social=f"{EMPRESAS[s % len(EMPRESAS)]} {SUFIJOS[(s // 5) % len(SUFIJOS)]} S.A.C.",
            estado="BAJA" if numero.endswith("0") else "ACTIVO",
            condicion="NO_HABIDO" if numero.endswith("9") else "HABIDO",
            direccion="Av. Simulada 123, San Isidro",
        )


class PagoSimulado:
    """Rechaza tarjetas terminadas en 0000 (CUS-06, flujo 3a)."""

    def cobrar(self, monto: Decimal, numero_tarjeta: str, referencia: str) -> ResultadoPago:
        digitos = "".join(c for c in numero_tarjeta if c.isdigit())
        if len(digitos) < 12:
            return ResultadoPago(False, None, "Número de tarjeta inválido")
        if digitos.endswith("0000"):
            return ResultadoPago(False, None, "Pago rechazado por la entidad emisora (simulado)")
        codigo = f"OP-{ahora():%Y%m%d}-{secrets.token_hex(4).upper()}"
        return ResultadoPago(True, codigo, f"Pago de S/ {monto:.2f} aprobado")


class CorreoSimulado:
    """Guarda la notificación en Mongo y, si hay SMTP (MailHog), también la envía."""

    def notificar(self, destinatario: str, asunto: str, cuerpo: str, id_solicitud: int | None) -> None:
        get_mongo().notificaciones.insert_one(
            {
                "id_solicitud": id_solicitud,
                "destinatario": destinatario,
                "asunto": asunto,
                "cuerpo": cuerpo,
                "fecha": ahora(),
                "leida": False,
            }
        )
        settings = get_settings()
        if not settings.notificaciones_smtp_habilitado or not settings.smtp_host:
            return
        try:
            msg = EmailMessage()
            msg["From"] = "notificaciones@simulif.pe"
            msg["To"] = destinatario
            msg["Subject"] = asunto
            msg.set_content(cuerpo)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=3) as smtp:
                smtp.send_message(msg)
        except OSError:
            log.info("SMTP no disponible; la notificación quedó solo en MongoDB")


identidad = IdentidadSimulada()
pasarela_pago = PagoSimulado()
notificador = CorreoSimulado()
