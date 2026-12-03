"""Generación de PDF: cargo de recepción, licencia con QR y resolución (patrón Factory Method)."""

import io
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfgen.canvas import Canvas

MUNICIPALIDAD = "MUNICIPALIDAD DISTRITAL DE SAN ISIDRO (SIMULADA)"
SUBGERENCIA = "Subgerencia de Licencias de Funcionamiento"


@dataclass
class DatosDocumento:
    titulo: str
    numero: str
    filas: list[tuple[str, str]]
    parrafos: list[str] = field(default_factory=list)
    url_qr: str | None = None
    fecha: datetime | None = None


class GeneradorPDF(ABC):
    titulo: str = ""

    def generar(self, datos: DatosDocumento) -> bytes:
        buffer = io.BytesIO()
        c = Canvas(buffer, pagesize=A4)
        ancho, alto = A4
        self._marca_agua(c, ancho, alto)
        self._encabezado(c, ancho, alto, datos)
        y = alto - 6.5 * cm
        for etiqueta, valor in datos.filas:
            c.setFont("Helvetica-Bold", 10)
            c.drawString(2.2 * cm, y, f"{etiqueta}:")
            c.setFont("Helvetica", 10)
            for i, linea in enumerate(_partir(valor, 70)):
                c.drawString(7 * cm, y - i * 0.5 * cm, linea)
            y -= 0.5 * cm * max(1, len(_partir(valor, 70))) + 0.25 * cm
        y -= 0.4 * cm
        c.setFont("Helvetica", 10)
        for parrafo in datos.parrafos:
            for linea in _partir(parrafo, 95):
                c.drawString(2.2 * cm, y, linea)
                y -= 0.5 * cm
            y -= 0.3 * cm
        self._contenido_extra(c, ancho, y, datos)
        c.setFont("Helvetica-Oblique", 8)
        c.setFillColor(colors.grey)
        c.drawString(
            2.2 * cm, 1.5 * cm, "Documento generado por SiMuLiF. Proyecto académico SW505 - sin validez legal."
        )
        c.showPage()
        c.save()
        return buffer.getvalue()

    def _encabezado(self, c: Canvas, ancho: float, alto: float, datos: DatosDocumento) -> None:
        c.setFillColor(colors.HexColor("#1e3a5f"))
        c.rect(0, alto - 3 * cm, ancho, 3 * cm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(2.2 * cm, alto - 1.5 * cm, MUNICIPALIDAD)
        c.setFont("Helvetica", 10)
        c.drawString(2.2 * cm, alto - 2.2 * cm, SUBGERENCIA)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(ancho / 2, alto - 4.3 * cm, datos.titulo)
        c.setFont("Helvetica", 11)
        fecha = (datos.fecha or datetime.now()).strftime("%d/%m/%Y %H:%M")
        c.drawCentredString(ancho / 2, alto - 5 * cm, f"N.° {datos.numero}  ·  {fecha}")

    def _marca_agua(self, c: Canvas, ancho: float, alto: float) -> None:
        c.saveState()
        c.setFillColor(colors.Color(0.85, 0.1, 0.1, alpha=0.08))
        c.setFont("Helvetica-Bold", 48)
        c.translate(ancho / 2, alto / 2)
        c.rotate(40)
        c.drawCentredString(0, 0, "DOCUMENTO SIMULADO")
        c.restoreState()

    @abstractmethod
    def _contenido_extra(self, c: Canvas, ancho: float, y: float, datos: DatosDocumento) -> None: ...


class GeneradorCargo(GeneradorPDF):
    def _contenido_extra(self, c: Canvas, ancho: float, y: float, datos: DatosDocumento) -> None:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(2.2 * cm, y - 0.5 * cm, "Conserve este cargo para consultar el estado de su trámite.")


class GeneradorLicencia(GeneradorPDF):
    def _contenido_extra(self, c: Canvas, ancho: float, y: float, datos: DatosDocumento) -> None:
        if not datos.url_qr:
            return
        widget = QrCodeWidget(datos.url_qr)
        x0, y0, x1, y1 = widget.getBounds()
        lado = 4.5 * cm
        dibujo = Drawing(lado, lado, transform=[lado / (x1 - x0), 0, 0, lado / (y1 - y0), 0, 0])
        dibujo.add(widget)
        renderPDF.draw(dibujo, c, ancho - lado - 2 * cm, max(y - lado, 2.5 * cm))
        c.setFont("Helvetica", 8)
        c.drawRightString(
            ancho - 2 * cm, max(y - lado, 2.5 * cm) - 0.4 * cm, "Verifique la autenticidad escaneando el QR"
        )


class GeneradorResolucion(GeneradorPDF):
    def _contenido_extra(self, c: Canvas, ancho: float, y: float, datos: DatosDocumento) -> None:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(
            2.2 * cm, y - 0.5 * cm, "Puede interponer recurso de reconsideración dentro de los 15 días hábiles."
        )


class FabricaPDF:
    _generadores: dict[str, type[GeneradorPDF]] = {
        "CARGO": GeneradorCargo,
        "LICENCIA": GeneradorLicencia,
        "RESOLUCION": GeneradorResolucion,
    }

    @classmethod
    def crear(cls, tipo: str) -> GeneradorPDF:
        return cls._generadores[tipo]()


def _partir(texto: str, ancho: int) -> list[str]:
    palabras, lineas, actual = str(texto).split(), [], ""
    for p in palabras:
        if len(actual) + len(p) + 1 > ancho:
            lineas.append(actual)
            actual = p
        else:
            actual = f"{actual} {p}".strip()
    if actual:
        lineas.append(actual)
    return lineas or [""]
