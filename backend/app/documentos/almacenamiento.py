"""Servicio de documentos (patrón Facade): valida, calcula SHA-256 y guarda en MinIO (RN-11)."""

import hashlib
import io
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache

from minio import Minio

from app.config import get_settings
from app.negocio.dominio.errores import ValidacionError

MAX_BYTES = 10 * 1024 * 1024

FIRMAS = {
    b"%PDF": ("application/pdf", "pdf"),
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
}


@dataclass(frozen=True)
class ArchivoValidado:
    contenido: bytes
    tipo_mime: str
    extension: str
    sha256: str
    tamano: int


def detectar_tipo(contenido: bytes) -> tuple[str, str]:
    """Tipo real del archivo por sus primeros bytes (magic bytes), no por la extensión."""
    for firma, tipo in FIRMAS.items():
        if contenido.startswith(firma):
            return tipo
    raise ValidacionError("Formato no permitido: solo PDF, JPG o PNG")


def validar_archivo(contenido: bytes) -> ArchivoValidado:
    if not contenido:
        raise ValidacionError("El archivo está vacío")
    if len(contenido) > MAX_BYTES:
        raise ValidacionError("El archivo supera el máximo de 10 MB")
    mime, ext = detectar_tipo(contenido)
    return ArchivoValidado(contenido, mime, ext, hashlib.sha256(contenido).hexdigest(), len(contenido))


def sanear_nombre(nombre: str | None) -> str:
    nombre = (nombre or "archivo").replace("\\", "/").split("/")[-1]
    limpio = "".join(c for c in nombre if c.isalnum() or c in "._- ()áéíóúñÁÉÍÓÚÑ")
    return (limpio or "archivo")[:200]


@lru_cache
def get_minio() -> Minio:
    s = get_settings()
    return Minio(s.minio_endpoint, s.minio_root_user, s.minio_root_password, secure=s.minio_secure)


class ServicioDocumentos:
    def nueva_clave(self, prefijo: str, tipo: str, extension: str) -> str:
        return f"{prefijo}/{tipo}/{uuid.uuid4().hex}.{extension}"

    def guardar(self, bucket: str, clave: str, contenido: bytes, tipo_mime: str) -> None:
        get_minio().put_object(bucket, clave, io.BytesIO(contenido), len(contenido), content_type=tipo_mime)

    def eliminar(self, bucket: str, clave: str) -> None:
        get_minio().remove_object(bucket, clave)

    def leer(self, bucket: str, clave: str) -> Iterator[bytes]:
        respuesta = get_minio().get_object(bucket, clave)
        try:
            yield from respuesta.stream(64 * 1024)
        finally:
            respuesta.close()
            respuesta.release_conn()


BUCKET_POR_TIPO = {
    "REQUISITO": "expedientes",
    "SUBSANACION": "expedientes",
    "FOTO_INSPECCION": "inspecciones",
    "CARGO": "emitidos",
    "LICENCIA": "emitidos",
    "RESOLUCION": "emitidos",
}

servicio_documentos = ServicioDocumentos()
