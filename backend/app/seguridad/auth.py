"""Autenticación JWT, hash de contraseñas y RBAC (RF-T01, RF-T02)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, Request

from app.config import get_settings
from app.negocio.dominio.enums import Rol
from app.negocio.dominio.errores import NoAutorizadoError, ProhibidoError


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verificar_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


@dataclass(frozen=True)
class UsuarioActual:
    id_usuario: int
    correo: str
    nombres: str
    roles: frozenset[str]
    id_solicitante: int | None

    def tiene(self, *roles: str) -> bool:
        return bool(self.roles.intersection(roles))

    @property
    def rol_principal(self) -> str:
        orden = [Rol.ADMIN, Rol.JEFE, Rol.INSPECTOR, Rol.EVALUADOR, Rol.MESA_PARTES, Rol.SOLICITANTE]
        return next((r.value for r in orden if r in self.roles), "")


def crear_token(usuario: UsuarioActual, tipo: str = "access") -> str:
    s = get_settings()
    duracion = timedelta(minutes=s.jwt_access_minutes) if tipo == "access" else timedelta(hours=s.jwt_refresh_hours)
    ahora = datetime.now(UTC)
    payload = {
        "sub": str(usuario.id_usuario),
        "correo": usuario.correo,
        "nombres": usuario.nombres,
        "roles": sorted(usuario.roles),
        "id_solicitante": usuario.id_solicitante,
        "tipo": tipo,
        "iat": ahora,
        "exp": ahora + duracion,
    }
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def decodificar_token(token: str, tipo: str = "access") -> UsuarioActual:
    try:
        datos = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise NoAutorizadoError("La sesión expiró") from exc
    except jwt.InvalidTokenError as exc:
        raise NoAutorizadoError("Token inválido") from exc
    if datos.get("tipo") != tipo:
        raise NoAutorizadoError("Tipo de token inválido")
    return UsuarioActual(
        id_usuario=int(datos["sub"]),
        correo=datos["correo"],
        nombres=datos["nombres"],
        roles=frozenset(datos["roles"]),
        id_solicitante=datos.get("id_solicitante"),
    )


def usuario_actual(request: Request) -> UsuarioActual:
    cabecera = request.headers.get("Authorization", "")
    if not cabecera.startswith("Bearer "):
        raise NoAutorizadoError("Se requiere iniciar sesión")
    usuario = decodificar_token(cabecera.removeprefix("Bearer ").strip())
    request.state.usuario = usuario
    return usuario


def requiere_rol(*roles: str) -> Callable[..., UsuarioActual]:
    """Dependencia de FastAPI que exige al menos uno de los roles indicados."""

    def dependencia(usuario: UsuarioActual = Depends(usuario_actual)) -> UsuarioActual:
        if not usuario.tiene(*roles):
            raise ProhibidoError("No tiene permiso para esta operación")
        return usuario

    return dependencia
