"""Pruebas de validación de archivos (RN-11) y generación de PDF (cargo, licencia con QR, resolución)."""

import pytest

from app.documentos.almacenamiento import MAX_BYTES, detectar_tipo, sanear_nombre, validar_archivo
from app.documentos.pdf import DatosDocumento, FabricaPDF
from app.negocio.dominio.errores import ValidacionError

PDF = b"%PDF-1.4\n%contenido"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 10
JPG = b"\xff\xd8\xff\xe0" + b"0" * 10


@pytest.mark.parametrize(("contenido", "mime"), [(PDF, "application/pdf"), (PNG, "image/png"), (JPG, "image/jpeg")])
def test_detecta_tipo_real_por_magic_bytes(contenido, mime):
    assert detectar_tipo(contenido)[0] == mime


def test_rechaza_ejecutable_renombrado():
    with pytest.raises(ValidacionError):
        validar_archivo(b"MZ\x90\x00 esto es un .exe")


def test_rechaza_vacio_y_mayor_a_10mb():
    with pytest.raises(ValidacionError):
        validar_archivo(b"")
    with pytest.raises(ValidacionError):
        validar_archivo(b"%PDF" + b"0" * MAX_BYTES)


def test_calcula_sha256():
    v = validar_archivo(PDF)
    assert len(v.sha256) == 64 and v.tamano == len(PDF)


def test_sanea_nombres_con_rutas():
    assert sanear_nombre("../../etc/passwd") == "passwd"
    assert sanear_nombre(None) == "archivo"
    assert sanear_nombre("plano <ubicación>.pdf") == "plano ubicación.pdf"


@pytest.mark.parametrize("tipo", ["CARGO", "LICENCIA", "RESOLUCION"])
def test_fabrica_genera_pdf_valido(tipo):
    datos = DatosDocumento(
        titulo="PRUEBA",
        numero="LIC-2026-000001",
        filas=[("Campo", "Valor " * 30)],
        parrafos=["Texto largo " * 20],
        url_qr="https://localhost/verificar/abc",
    )
    contenido = FabricaPDF.crear(tipo).generar(datos)
    assert contenido.startswith(b"%PDF")
    assert len(contenido) > 1000
