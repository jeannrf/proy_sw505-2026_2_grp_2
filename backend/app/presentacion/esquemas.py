"""Esquemas Pydantic de entrada de la API (validación en el borde, RNF de seguridad)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field

from app.negocio.dominio.enums import (
    NivelRiesgo,
    ResultadoDecision,
    ResultadoInspeccion,
    ResultadoZonificacion,
    TipoPersona,
)


class LoginIn(BaseModel):
    correo: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str


class RepresentanteIn(BaseModel):
    dni: str = Field(pattern=r"^\d{8}$")
    nombres: str = Field(min_length=2, max_length=100)
    apellidos: str = Field(min_length=2, max_length=100)
    cargo: str = Field(min_length=2, max_length=80)
    partida_registral: str = Field(min_length=3, max_length=20)
    asiento: str | None = Field(default=None, max_length=20)
    fecha_vigencia_poder: date


class RegistroIn(BaseModel):
    tipo_persona: TipoPersona
    numero_documento: str = Field(pattern=r"^(\d{8}|(10|20)\d{9})$")
    correo: EmailStr
    password: str = Field(min_length=8, max_length=128)
    telefono: str | None = Field(default=None, max_length=20)
    direccion_contacto: str | None = Field(default=None, max_length=250)
    representantes: list[RepresentanteIn] = []


class RiesgoIn(BaseModel):
    id_actividad: int
    area_m2: Decimal = Field(gt=0, le=50000)
    aforo: int = Field(ge=1)


class EstablecimientoIn(RiesgoIn):
    nombre_comercial: str = Field(min_length=2, max_length=150)
    direccion: str = Field(min_length=5, max_length=250)
    referencia: str | None = Field(default=None, max_length=250)
    codigo_catastral: str | None = Field(default=None, max_length=30)
    id_zona: int
    numero_pisos: int = Field(ge=1)
    tiene_sotano: bool = False
    es_patrimonio_cultural: bool = False


class SolicitudIn(BaseModel):
    id_establecimiento: int
    id_procedimiento: int
    fecha_fin_vigencia: date | None = None


class PagoIn(BaseModel):
    numero_tarjeta: str = Field(min_length=12, max_length=23)


class PresentarIn(BaseModel):
    acepta_declaracion: bool


class MarcaRequisitoIn(BaseModel):
    id_req_solicitud: int
    conforme: bool
    comentario: str | None = Field(default=None, max_length=500)


class VerificacionIn(BaseModel):
    requisitos: list[MarcaRequisitoIn]


class ZonificacionIn(BaseModel):
    resultado: ResultadoZonificacion
    sustento: str = Field(min_length=10, max_length=1000)
    nivel_riesgo_reclasificado: NivelRiesgo | None = None


class ObservacionIn(BaseModel):
    texto: str = Field(min_length=5, max_length=1000)
    codigo_requisito: str | None = None


class ObservacionesIn(BaseModel):
    observaciones: list[ObservacionIn] = Field(min_length=1)


class RespuestaIn(BaseModel):
    id_observacion: str
    texto: str = Field(min_length=3, max_length=1000)
    ids_documento: list[int] = []


class SubsanacionIn(BaseModel):
    respuestas: list[RespuestaIn] = Field(min_length=1)


class RevisionIn(BaseModel):
    id_observacion: str
    levantada: bool
    comentario: str | None = Field(default=None, max_length=500)


class RevisionesIn(BaseModel):
    revisiones: list[RevisionIn] = Field(min_length=1)


class ProgramarInspeccionIn(BaseModel):
    id_inspector: int
    fecha_programada: datetime


class ItemInspeccionIn(BaseModel):
    codigo: str
    pregunta: str
    respuesta: str = Field(pattern=r"^(CUMPLE|NO_CUMPLE|NO_APLICA)$")
    comentario: str | None = Field(default=None, max_length=500)
    ids_foto: list[int] = []


class ResultadoInspeccionIn(BaseModel):
    items: list[ItemInspeccionIn] = Field(min_length=1)
    resultado: ResultadoInspeccion
    observaciones: list[str] = []


class DecisionIn(BaseModel):
    resultado: ResultadoDecision
    sustento: str = Field(min_length=10, max_length=2000)


class UsuarioInternoIn(BaseModel):
    correo: EmailStr
    nombres: str = Field(min_length=3, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    roles: list[str] = Field(min_length=1)


class ActivoIn(BaseModel):
    activo: bool


class ParametroIn(BaseModel):
    valor: str = Field(min_length=1, max_length=100)
