"""Auditoría de permisos: todo endpoint no público exige sesión y cada rol queda limitado a lo suyo (RF-T02)."""

import re

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.seguridad.auth import UsuarioActual, crear_token

client = TestClient(app, raise_server_exceptions=False)

PUBLICOS = {
    ("post", "/api/v1/auth/login"),
    ("post", "/api/v1/auth/refresh"),
    ("get", "/api/v1/consultas/identidad/{tipo}/{numero}"),
    ("post", "/api/v1/solicitantes"),
    ("get", "/api/v1/catalogos"),
    ("get", "/api/v1/publico/expedientes"),
    ("get", "/api/v1/publico/licencias/{codigo}"),
    ("get", "/api/health"),
}

RUTAS = [
    (metodo, ruta)
    for ruta, operaciones in app.openapi()["paths"].items()
    for metodo in operaciones
    if (metodo, ruta) not in PUBLICOS
]


def url(ruta: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", ruta)


def cabecera(*roles: str) -> dict[str, str]:
    u = UsuarioActual(999, "x@y.pe", "X", frozenset(roles), 999 if "SOLICITANTE" in roles else None)
    return {"Authorization": f"Bearer {crear_token(u)}"}


def test_hay_endpoints_protegidos():
    assert len(RUTAS) > 30


@pytest.mark.parametrize(("metodo", "ruta"), RUTAS)
def test_sin_token_responde_401(metodo, ruta):
    assert client.request(metodo.upper(), url(ruta)).status_code == 401


# (método, ruta, roles que SÍ pueden) → cualquier otro rol recibe 403 antes de tocar la base de datos
MATRIZ = [
    ("get", "/api/v1/bandeja", {"MESA_PARTES", "EVALUADOR", "INSPECTOR", "JEFE", "ADMIN"}),
    ("put", "/api/v1/solicitudes/1/verificacion", {"MESA_PARTES"}),
    ("get", "/api/v1/solicitudes/1/zonificacion/sugerencia", {"EVALUADOR"}),
    ("put", "/api/v1/solicitudes/1/zonificacion", {"EVALUADOR"}),
    ("post", "/api/v1/solicitudes/1/inspecciones", {"JEFE"}),
    ("get", "/api/v1/usuarios/inspectores", {"JEFE"}),
    ("get", "/api/v1/inspecciones/1/plantilla", {"INSPECTOR"}),
    ("put", "/api/v1/inspecciones/1/resultado", {"INSPECTOR"}),
    ("post", "/api/v1/solicitudes/1/decision", {"JEFE"}),
    ("post", "/api/v1/solicitudes/1/observaciones", {"MESA_PARTES", "EVALUADOR", "INSPECTOR"}),
    ("get", "/api/v1/reportes/indicadores", {"JEFE", "ADMIN"}),
    ("get", "/api/v1/auditoria", {"JEFE", "ADMIN"}),
    ("get", "/api/v1/admin/usuarios", {"ADMIN"}),
    ("post", "/api/v1/admin/tareas/plazos", {"ADMIN"}),
    ("post", "/api/v1/solicitudes", {"SOLICITANTE"}),
    ("post", "/api/v1/solicitudes/1/presentar", {"SOLICITANTE"}),
    ("post", "/api/v1/solicitudes/1/pagos", {"SOLICITANTE"}),
    ("get", "/api/v1/mis-solicitudes", {"SOLICITANTE"}),
    ("post", "/api/v1/establecimientos", {"SOLICITANTE"}),
]
ROLES = ["SOLICITANTE", "MESA_PARTES", "EVALUADOR", "INSPECTOR", "JEFE", "ADMIN"]
CASOS = [(m, r, rol) for m, r, permitidos in MATRIZ for rol in ROLES if rol not in permitidos]


@pytest.mark.parametrize(("metodo", "ruta", "rol"), CASOS)
def test_rol_no_autorizado_responde_403(metodo, ruta, rol):
    r = client.request(metodo.upper(), ruta, headers=cabecera(rol), json={})
    assert r.status_code == 403, f"{rol} no debería poder {metodo.upper()} {ruta}"
