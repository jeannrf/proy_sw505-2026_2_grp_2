"""CUS-18 Administrar usuarios internos, parámetros y catálogos básicos."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.negocio.casos_uso.comun import confirmar
from app.negocio.dominio.enums import ROLES_INTERNOS
from app.negocio.dominio.errores import ConflictoError, NoEncontradoError, ValidacionError
from app.seguridad.auth import hash_password


def listar_usuarios(db: Session) -> list[m.Usuario]:
    return list(db.scalars(select(m.Usuario).order_by(m.Usuario.id_usuario)).all())


def crear_usuario_interno(db: Session, correo: str, nombres: str, password: str, roles: list[str]) -> m.Usuario:
    if not roles or not set(roles) <= ROLES_INTERNOS:
        raise ValidacionError("Elija uno o más roles internos válidos")
    correo = correo.lower().strip()
    if db.scalar(select(m.Usuario.id_usuario).where(m.Usuario.correo == correo)):
        raise ConflictoError("El correo ya está registrado")
    filas = list(db.scalars(select(m.Rol).where(m.Rol.codigo.in_(roles))).all())
    usuario = m.Usuario(correo=correo, nombres=nombres, password_hash=hash_password(password), roles=filas)
    db.add(usuario)
    confirmar(db)
    return usuario


def cambiar_estado_usuario(db: Session, id_usuario: int, activo: bool) -> m.Usuario:
    usuario = db.get(m.Usuario, id_usuario)
    if usuario is None:
        raise NoEncontradoError("Usuario no encontrado")
    usuario.activo = activo
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    confirmar(db)
    return usuario


def listar_parametros(db: Session) -> list[m.Parametro]:
    return list(db.scalars(select(m.Parametro).order_by(m.Parametro.clave)).all())


def actualizar_parametro(db: Session, clave: str, valor: str) -> m.Parametro:
    p = db.get(m.Parametro, clave)
    if p is None:
        raise NoEncontradoError("Parámetro no encontrado")
    if clave.startswith(("PLAZO_", "MAX_", "INTENTOS_", "MINUTOS_")) and not (valor.isdigit() and int(valor) > 0):
        raise ValidacionError("El valor debe ser un entero positivo")
    p.valor = valor
    confirmar(db)
    return p


def cambiar_estado_actividad(db: Session, id_actividad: int, activo: bool) -> m.ActividadEconomica:
    act = db.get(m.ActividadEconomica, id_actividad)
    if act is None:
        raise NoEncontradoError("Actividad no encontrada")
    act.activo = activo  # no se elimina: solo se desactiva (CUS-18, flujo alternativo)
    confirmar(db)
    return act
