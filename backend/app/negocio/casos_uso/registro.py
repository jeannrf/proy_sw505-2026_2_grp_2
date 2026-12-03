"""CUS-01 Iniciar sesión y CUS-02 Registrar solicitante y representante."""

from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.integracion.simulados import identidad
from app.negocio.casos_uso.comun import ahora, confirmar, parametro_int
from app.negocio.dominio.enums import Rol, TipoPersona
from app.negocio.dominio.errores import ConflictoError, NoAutorizadoError, ValidacionError
from app.negocio.puertos.integraciones import DatosIdentidad
from app.observabilidad.auditoria import auditar
from app.seguridad.auth import UsuarioActual, hash_password, verificar_password


def a_usuario_actual(u: m.Usuario) -> UsuarioActual:
    return UsuarioActual(u.id_usuario, u.correo, u.nombres, frozenset(u.codigos_rol), u.id_solicitante)


def iniciar_sesion(db: Session, correo: str, password: str, ip: str | None) -> UsuarioActual:
    usuario = db.scalar(select(m.Usuario).where(m.Usuario.correo == correo.lower().strip()))
    mensaje_generico = "Correo o contraseña incorrectos"
    if usuario is None:
        auditar("LOGIN_FAIL", None, f"usuario/{correo}", "NO_EXISTE", ip)
        raise NoAutorizadoError(mensaje_generico)
    if not usuario.activo:
        auditar("LOGIN_FAIL", usuario.id_usuario, "sesion", "INACTIVO", ip)
        raise NoAutorizadoError("La cuenta está inactiva")
    if usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora():
        auditar("LOGIN_FAIL", usuario.id_usuario, "sesion", "BLOQUEADO", ip)
        raise NoAutorizadoError("Cuenta bloqueada temporalmente por intentos fallidos. Intente más tarde.")
    if not verificar_password(password, usuario.password_hash):
        usuario.intentos_fallidos += 1
        if usuario.intentos_fallidos >= parametro_int(db, "INTENTOS_LOGIN_MAX", 5):
            usuario.bloqueado_hasta = ahora() + timedelta(minutes=parametro_int(db, "MINUTOS_BLOQUEO_LOGIN", 15))
            usuario.intentos_fallidos = 0
        db.commit()
        auditar("LOGIN_FAIL", usuario.id_usuario, "sesion", "PASSWORD", ip)
        raise NoAutorizadoError(mensaje_generico)
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    db.commit()
    auditar("LOGIN_OK", usuario.id_usuario, "sesion", "OK", ip)
    return a_usuario_actual(usuario)


def consultar_identidad(tipo_documento: str, numero: str) -> DatosIdentidad:
    return identidad.consultar(tipo_documento, numero)


@dataclass
class DatosRepresentante:
    dni: str
    nombres: str
    apellidos: str
    cargo: str
    partida_registral: str
    fecha_vigencia_poder: date
    asiento: str | None = None


@dataclass
class DatosRegistro:
    tipo_persona: TipoPersona
    numero_documento: str
    correo: str
    password: str
    telefono: str | None = None
    direccion_contacto: str | None = None
    representantes: list[DatosRepresentante] = field(default_factory=list)


def registrar_solicitante(db: Session, datos: DatosRegistro) -> m.Usuario:
    tipo_doc = "DNI" if datos.tipo_persona == TipoPersona.NATURAL else "RUC"
    ident = identidad.consultar(tipo_doc, datos.numero_documento)
    if not ident.encontrado:
        raise ValidacionError(f"El {tipo_doc} no fue encontrado en {'RENIEC' if tipo_doc == 'DNI' else 'SUNAT'}")
    if not ident.valido:
        raise ValidacionError("El RUC debe figurar como ACTIVO y HABIDO en SUNAT")
    if datos.tipo_persona == TipoPersona.JURIDICA and not datos.representantes:
        raise ValidacionError("Una persona jurídica debe registrar al menos un representante")
    correo = datos.correo.lower().strip()
    if db.scalar(select(m.Solicitante.id_solicitante).where(m.Solicitante.numero_documento == datos.numero_documento)):
        raise ConflictoError("El documento ya está registrado. Use la opción de recuperar cuenta.")
    if db.scalar(select(m.Usuario.id_usuario).where(m.Usuario.correo == correo)):
        raise ConflictoError("El correo ya está registrado")
    for rep in datos.representantes:
        rep_ident = identidad.consultar("DNI", rep.dni)
        if not rep_ident.encontrado:
            raise ValidacionError(f"El DNI del representante {rep.dni} no fue encontrado en RENIEC")

    solicitante = m.Solicitante(
        tipo_persona=datos.tipo_persona,
        tipo_documento=tipo_doc,
        numero_documento=datos.numero_documento,
        nombres=ident.nombres,
        apellidos=ident.apellidos,
        razon_social=ident.razon_social,
        correo=correo,
        telefono=datos.telefono,
        direccion_contacto=datos.direccion_contacto or ident.direccion,
    )
    db.add(solicitante)
    db.flush()
    for rep in datos.representantes:
        db.add(m.Representante(id_solicitante=solicitante.id_solicitante, **rep.__dict__))
    rol = db.scalar(select(m.Rol).where(m.Rol.codigo == Rol.SOLICITANTE))
    usuario = m.Usuario(
        correo=correo,
        password_hash=hash_password(datos.password),
        nombres=solicitante.nombre_mostrar,
        id_solicitante=solicitante.id_solicitante,
        roles=[rol] if rol else [],
    )
    db.add(usuario)
    confirmar(db)
    auditar("REGISTRO_SOLICITANTE", usuario.id_usuario, f"solicitante/{solicitante.id_solicitante}", "OK")
    return usuario


def agregar_representante(db: Session, usuario: UsuarioActual, rep: DatosRepresentante) -> m.Representante:
    if usuario.id_solicitante is None:
        raise ValidacionError("El usuario no es un solicitante")
    if not identidad.consultar("DNI", rep.dni).encontrado:
        raise ValidacionError("El DNI del representante no fue encontrado en RENIEC")
    nuevo = m.Representante(id_solicitante=usuario.id_solicitante, **rep.__dict__)
    db.add(nuevo)
    confirmar(db)
    return nuevo
