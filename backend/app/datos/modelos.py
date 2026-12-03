"""Modelos SQLAlchemy 2 mapeados al esquema `licencias` (database/sql/01_schema.sql)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Integer, SmallInteger, String
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Valores de los tipos ENUM de PostgreSQL (database/sql/01_schema.sql)
ENUMS_PG: dict[str, tuple[str, ...]] = {
    "tipo_persona": ("NATURAL", "JURIDICA"),
    "tipo_documento": ("DNI", "RUC"),
    "nivel_riesgo": ("BAJO", "MEDIO", "ALTO", "MUY_ALTO"),
    "tipo_itse": ("PREVIA", "POSTERIOR"),
    "estado_solicitud": (
        "BORRADOR",
        "PRESENTADO",
        "EN_EVALUACION",
        "EN_INSPECCION",
        "PENDIENTE_DECISION",
        "OBSERVADO",
        "SUBSANADO",
        "LICENCIA_EMITIDA",
        "DENEGADO",
        "IMPROCEDENTE",
        "ABANDONADO",
    ),
    "etapa_expediente": ("VERIFICACION", "EVALUACION", "INSPECCION"),
    "estado_requisito": ("PENDIENTE", "ADJUNTADO", "CONFORME", "OBSERVADO"),
    "tipo_doc_archivo": ("REQUISITO", "SUBSANACION", "FOTO_INSPECCION", "CARGO", "LICENCIA", "RESOLUCION"),
    "estado_pago": ("PENDIENTE", "CONFIRMADO", "RECHAZADO"),
    "resultado_zonif": ("COMPATIBLE", "NO_COMPATIBLE", "NO_REGISTRADO"),
    "estado_inspeccion": ("PROGRAMADA", "REALIZADA", "CANCELADA"),
    "resultado_insp": ("FAVORABLE", "DESFAVORABLE"),
    "resultado_decision": ("APROBADA", "DENEGADA", "IMPROCEDENTE"),
    "tipo_vigencia": ("INDETERMINADA", "TEMPORAL"),
    "estado_licencia": ("VIGENTE", "SUSPENDIDA", "REVOCADA", "VENCIDA"),
    "aplica_persona": ("NATURAL", "JURIDICA", "AMBAS"),
    "condicion_especial": ("NINGUNA", "PATRIMONIO", "AUT_SECTORIAL", "TITULO_PROF"),
    "criterio_riesgo": ("AREA", "AFORO"),
}


def pg_enum(nombre: str) -> ENUM:
    """Tipo ENUM ya creado por el script SQL; SQLAlchemy no lo vuelve a crear."""
    return ENUM(*ENUMS_PG[nombre], name=nombre, create_type=False)


class Base(DeclarativeBase):
    pass


class Rol(Base):
    __tablename__ = "rol"
    id_rol: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    descripcion: Mapped[str] = mapped_column(String(100))


class UsuarioRol(Base):
    __tablename__ = "usuario_rol"
    id_usuario: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"), primary_key=True)
    id_rol: Mapped[int] = mapped_column(ForeignKey("rol.id_rol"), primary_key=True)


class Solicitante(Base):
    __tablename__ = "solicitante"
    id_solicitante: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tipo_persona: Mapped[str] = mapped_column(pg_enum("tipo_persona"))
    tipo_documento: Mapped[str] = mapped_column(pg_enum("tipo_documento"))
    numero_documento: Mapped[str] = mapped_column(String(11), unique=True)
    nombres: Mapped[str | None]
    apellidos: Mapped[str | None]
    razon_social: Mapped[str | None]
    correo: Mapped[str]
    telefono: Mapped[str | None]
    direccion_contacto: Mapped[str | None]
    creado_en: Mapped[datetime] = mapped_column(server_default="now()")

    representantes: Mapped[list["Representante"]] = relationship(back_populates="solicitante")

    @property
    def nombre_mostrar(self) -> str:
        if self.tipo_persona == "JURIDICA":
            return self.razon_social or ""
        return f"{self.nombres or ''} {self.apellidos or ''}".strip()


class Usuario(Base):
    __tablename__ = "usuario"
    id_usuario: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    correo: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str]
    nombres: Mapped[str]
    activo: Mapped[bool] = mapped_column(default=True)
    intentos_fallidos: Mapped[int] = mapped_column(SmallInteger, default=0)
    bloqueado_hasta: Mapped[datetime | None]
    id_solicitante: Mapped[int | None] = mapped_column(ForeignKey("solicitante.id_solicitante"))
    creado_en: Mapped[datetime] = mapped_column(server_default="now()")

    roles: Mapped[list[Rol]] = relationship(secondary="usuario_rol", lazy="selectin")
    solicitante: Mapped[Solicitante | None] = relationship()

    @property
    def codigos_rol(self) -> list[str]:
        return [r.codigo for r in self.roles]


class Representante(Base):
    __tablename__ = "representante"
    id_representante: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitante: Mapped[int] = mapped_column(ForeignKey("solicitante.id_solicitante"))
    dni: Mapped[str] = mapped_column(String(8))
    nombres: Mapped[str]
    apellidos: Mapped[str]
    cargo: Mapped[str]
    partida_registral: Mapped[str]
    asiento: Mapped[str | None]
    fecha_vigencia_poder: Mapped[date]

    solicitante: Mapped[Solicitante] = relationship(back_populates="representantes")


class ActividadEconomica(Base):
    __tablename__ = "actividad_economica"
    id_actividad: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo_ciiu: Mapped[str] = mapped_column(String(6), unique=True)
    descripcion: Mapped[str]
    riesgo_base: Mapped[str] = mapped_column(pg_enum("nivel_riesgo"))
    requiere_autorizacion_sectorial: Mapped[bool] = mapped_column(default=False)
    requiere_titulo_profesional: Mapped[bool] = mapped_column(default=False)
    activo: Mapped[bool] = mapped_column(default=True)


class Zona(Base):
    __tablename__ = "zona"
    id_zona: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descripcion: Mapped[str]
    ubigeo: Mapped[str] = mapped_column(String(6))


class CompatibilidadUso(Base):
    __tablename__ = "compatibilidad_uso"
    id_zona: Mapped[int] = mapped_column(ForeignKey("zona.id_zona"), primary_key=True)
    id_actividad: Mapped[int] = mapped_column(ForeignKey("actividad_economica.id_actividad"), primary_key=True)
    compatible: Mapped[bool]
    observacion: Mapped[str | None]


class UmbralRiesgo(Base):
    __tablename__ = "umbral_riesgo"
    id_umbral: Mapped[int] = mapped_column(Integer, primary_key=True)
    criterio: Mapped[str] = mapped_column(pg_enum("criterio_riesgo"))
    valor_desde: Mapped[Decimal]
    valor_hasta: Mapped[Decimal | None]
    nivel: Mapped[str] = mapped_column(pg_enum("nivel_riesgo"))


class Procedimiento(Base):
    __tablename__ = "procedimiento"
    id_procedimiento: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    nombre: Mapped[str]
    costo_derecho: Mapped[Decimal]
    activo: Mapped[bool] = mapped_column(default=True)


class Requisito(Base):
    __tablename__ = "requisito"
    id_requisito: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    descripcion: Mapped[str]
    formato_permitido: Mapped[str]


class Parametro(Base):
    __tablename__ = "parametro"
    clave: Mapped[str] = mapped_column(String(50), primary_key=True)
    valor: Mapped[str]
    descripcion: Mapped[str]


class Feriado(Base):
    __tablename__ = "feriado"
    fecha: Mapped[date] = mapped_column(primary_key=True)
    descripcion: Mapped[str]


class Establecimiento(Base):
    __tablename__ = "establecimiento"
    id_establecimiento: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitante: Mapped[int] = mapped_column(ForeignKey("solicitante.id_solicitante"))
    nombre_comercial: Mapped[str]
    direccion: Mapped[str]
    referencia: Mapped[str | None]
    ubigeo: Mapped[str] = mapped_column(String(6))
    codigo_catastral: Mapped[str | None]
    id_zona: Mapped[int] = mapped_column(ForeignKey("zona.id_zona"))
    id_actividad: Mapped[int] = mapped_column(ForeignKey("actividad_economica.id_actividad"))
    area_m2: Mapped[Decimal]
    aforo: Mapped[int]
    numero_pisos: Mapped[int] = mapped_column(SmallInteger)
    tiene_sotano: Mapped[bool] = mapped_column(default=False)
    es_patrimonio_cultural: Mapped[bool] = mapped_column(default=False)
    nivel_riesgo_calculado: Mapped[str] = mapped_column(pg_enum("nivel_riesgo"))
    creado_en: Mapped[datetime] = mapped_column(server_default="now()")

    zona: Mapped[Zona] = relationship(lazy="joined")
    actividad: Mapped[ActividadEconomica] = relationship(lazy="joined")
    solicitante: Mapped[Solicitante] = relationship()


class Solicitud(Base):
    __tablename__ = "solicitud"
    id_solicitud: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    codigo_expediente: Mapped[str | None] = mapped_column(String(20), unique=True)
    id_solicitante: Mapped[int] = mapped_column(ForeignKey("solicitante.id_solicitante"))
    id_establecimiento: Mapped[int] = mapped_column(ForeignKey("establecimiento.id_establecimiento"))
    id_procedimiento: Mapped[int] = mapped_column(ForeignKey("procedimiento.id_procedimiento"))
    estado: Mapped[str] = mapped_column(pg_enum("estado_solicitud"), default="BORRADOR")
    nivel_riesgo: Mapped[str | None] = mapped_column(pg_enum("nivel_riesgo"))
    tipo_itse: Mapped[str | None] = mapped_column(pg_enum("tipo_itse"))
    etapa_observada: Mapped[str | None] = mapped_column(pg_enum("etapa_expediente"))
    fecha_creacion: Mapped[datetime] = mapped_column(server_default="now()")
    fecha_presentacion: Mapped[datetime | None]
    fecha_limite_evaluacion: Mapped[date | None]
    fecha_limite_subsanacion: Mapped[date | None]
    dias_suspendidos: Mapped[int] = mapped_column(default=0)
    silencio_positivo_aplicable: Mapped[bool] = mapped_column(default=False)
    fecha_fin_vigencia_solicitada: Mapped[date | None]
    version: Mapped[int] = mapped_column(default=0)

    # Bloqueo optimista: si la versión cambió, SQLAlchemy lanza StaleDataError (→ 409)
    __mapper_args__ = {"version_id_col": version, "version_id_generator": lambda v: (v or 0) + 1}

    solicitante: Mapped[Solicitante] = relationship(lazy="joined")
    establecimiento: Mapped[Establecimiento] = relationship(lazy="joined")
    procedimiento: Mapped[Procedimiento] = relationship(lazy="joined")
    requisitos: Mapped[list["RequisitoSolicitud"]] = relationship(
        back_populates="solicitud", cascade="all, delete-orphan", order_by="RequisitoSolicitud.id_req_solicitud"
    )
    documentos: Mapped[list["Documento"]] = relationship(
        back_populates="solicitud", cascade="all, delete-orphan", order_by="Documento.id_documento"
    )
    pagos: Mapped[list["Pago"]] = relationship(cascade="all, delete-orphan", order_by="Pago.id_pago")
    evaluacion: Mapped["EvaluacionZonificacion | None"] = relationship()
    inspecciones: Mapped[list["Inspeccion"]] = relationship(order_by="Inspeccion.id_inspeccion")
    decision: Mapped["Decision | None"] = relationship()
    licencia: Mapped["Licencia | None"] = relationship()

    @property
    def pago_confirmado(self) -> bool:
        return any(p.estado == "CONFIRMADO" for p in self.pagos)


class RequisitoSolicitud(Base):
    __tablename__ = "requisito_solicitud"
    id_req_solicitud: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitud: Mapped[int] = mapped_column(ForeignKey("solicitud.id_solicitud"))
    id_requisito: Mapped[int] = mapped_column(ForeignKey("requisito.id_requisito"))
    obligatorio: Mapped[bool]
    estado: Mapped[str] = mapped_column(pg_enum("estado_requisito"), default="PENDIENTE")
    comentario_verificacion: Mapped[str | None]

    solicitud: Mapped[Solicitud] = relationship(back_populates="requisitos")
    requisito: Mapped[Requisito] = relationship(lazy="joined")


class Documento(Base):
    __tablename__ = "documento"
    id_documento: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitud: Mapped[int] = mapped_column(ForeignKey("solicitud.id_solicitud"))
    id_req_solicitud: Mapped[int | None] = mapped_column(ForeignKey("requisito_solicitud.id_req_solicitud"))
    tipo: Mapped[str] = mapped_column(pg_enum("tipo_doc_archivo"))
    nombre_original: Mapped[str]
    clave_objeto: Mapped[str] = mapped_column(String(300), unique=True)
    tipo_mime: Mapped[str]
    tamano_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    subido_por: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    fecha_subida: Mapped[datetime] = mapped_column(server_default="now()")

    solicitud: Mapped[Solicitud] = relationship(back_populates="documentos")


class Pago(Base):
    __tablename__ = "pago"
    id_pago: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitud: Mapped[int] = mapped_column(ForeignKey("solicitud.id_solicitud"))
    monto: Mapped[Decimal]
    codigo_operacion: Mapped[str | None] = mapped_column(String(40), unique=True)
    estado: Mapped[str] = mapped_column(pg_enum("estado_pago"), default="PENDIENTE")
    fecha: Mapped[datetime] = mapped_column(server_default="now()")


class EvaluacionZonificacion(Base):
    __tablename__ = "evaluacion_zonificacion"
    id_evaluacion: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitud: Mapped[int] = mapped_column(ForeignKey("solicitud.id_solicitud"), unique=True)
    id_zona: Mapped[int] = mapped_column(ForeignKey("zona.id_zona"))
    resultado: Mapped[str] = mapped_column(pg_enum("resultado_zonif"))
    sustento: Mapped[str]
    nivel_riesgo_reclasificado: Mapped[str | None] = mapped_column(pg_enum("nivel_riesgo"))
    id_evaluador: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    fecha: Mapped[datetime] = mapped_column(server_default="now()")


class Inspeccion(Base):
    __tablename__ = "inspeccion"
    id_inspeccion: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitud: Mapped[int] = mapped_column(ForeignKey("solicitud.id_solicitud"))
    tipo: Mapped[str] = mapped_column(pg_enum("tipo_itse"))
    id_inspector: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    fecha_programada: Mapped[datetime]
    fecha_realizada: Mapped[datetime | None]
    estado: Mapped[str] = mapped_column(pg_enum("estado_inspeccion"), default="PROGRAMADA")
    resultado: Mapped[str | None] = mapped_column(pg_enum("resultado_insp"))
    id_formulario: Mapped[str | None] = mapped_column(String(24))

    inspector: Mapped[Usuario] = relationship(lazy="joined")


class Decision(Base):
    __tablename__ = "decision"
    id_decision: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    id_solicitud: Mapped[int] = mapped_column(ForeignKey("solicitud.id_solicitud"), unique=True)
    resultado: Mapped[str] = mapped_column(pg_enum("resultado_decision"))
    sustento: Mapped[str]
    id_usuario: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    fecha: Mapped[datetime] = mapped_column(server_default="now()")
    id_documento_resolucion: Mapped[int | None] = mapped_column(ForeignKey("documento.id_documento"))


class Licencia(Base):
    __tablename__ = "licencia"
    id_licencia: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    numero_licencia: Mapped[str] = mapped_column(String(20), unique=True)
    id_solicitud: Mapped[int] = mapped_column(ForeignKey("solicitud.id_solicitud"), unique=True)
    fecha_emision: Mapped[datetime] = mapped_column(server_default="now()")
    tipo_vigencia: Mapped[str] = mapped_column(pg_enum("tipo_vigencia"))
    fecha_fin_vigencia: Mapped[date | None]
    estado: Mapped[str] = mapped_column(pg_enum("estado_licencia"), default="VIGENTE")
    codigo_verificacion: Mapped[str] = mapped_column(String(32), unique=True)
    id_documento_pdf: Mapped[int | None] = mapped_column(ForeignKey("documento.id_documento"))

    solicitud: Mapped[Solicitud] = relationship(lazy="joined", overlaps="licencia")
