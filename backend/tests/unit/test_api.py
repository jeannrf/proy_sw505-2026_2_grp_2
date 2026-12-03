"""Pruebas de la capa HTTP que no requieren base de datos: seguridad, formato de error y validación."""

from fastapi.testclient import TestClient

from app.main import app
from app.seguridad.auth import UsuarioActual, crear_token, decodificar_token, hash_password, verificar_password

client = TestClient(app, raise_server_exceptions=False)


def token(*roles: str) -> dict[str, str]:
    u = UsuarioActual(1, "a@b.pe", "Prueba", frozenset(roles), None)
    return {"Authorization": f"Bearer {crear_token(u)}"}


def test_sin_token_responde_401_con_formato_uniforme():
    r = client.get("/api/v1/bandeja")
    assert r.status_code == 401
    cuerpo = r.json()["error"]
    assert cuerpo["codigo"] == "NO_AUTORIZADO"
    assert cuerpo["correlation_id"] == r.headers["X-Correlation-Id"]


def test_rol_incorrecto_responde_403():
    r = client.get("/api/v1/admin/usuarios", headers=token("SOLICITANTE"))
    assert r.status_code == 403
    assert r.json()["error"]["codigo"] == "PROHIBIDO"


def test_token_manipulado_es_rechazado():
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


def test_refresh_token_no_sirve_como_access():
    u = UsuarioActual(1, "a@b.pe", "Prueba", frozenset({"JEFE"}), None)
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {crear_token(u, 'refresh')}"})
    assert r.status_code == 401


def test_auth_me_con_token_valido():
    r = client.get("/api/v1/auth/me", headers=token("JEFE"))
    assert r.status_code == 200
    assert r.json()["roles"] == ["JEFE"]


def test_validacion_de_entrada_devuelve_422():
    r = client.post("/api/v1/auth/login", json={"correo": "no-es-correo", "password": ""})
    assert r.status_code == 422
    assert r.json()["error"]["codigo"] == "VALIDACION"


def test_consulta_identidad_simulada_es_publica():
    r = client.get("/api/v1/consultas/identidad/DNI/45678912")
    assert r.status_code == 200 and r.json()["valido"] is True


def test_correlation_id_se_propaga():
    r = client.get("/api/v1/consultas/identidad/DNI/45678912", headers={"X-Correlation-Id": "abc123"})
    assert r.headers["X-Correlation-Id"] == "abc123"


def test_hash_bcrypt_compatible_con_pgcrypto():
    assert verificar_password("Simulif2026!", hash_password("Simulif2026!"))
    # hash $2a$ como el que genera pgcrypto en la semilla
    import bcrypt

    h = bcrypt.hashpw(b"Simulif2026!", bcrypt.gensalt(4, prefix=b"2a")).decode()
    assert verificar_password("Simulif2026!", h)
    assert not verificar_password("otra", h)


def test_token_ida_y_vuelta():
    u = UsuarioActual(7, "x@y.pe", "X", frozenset({"SOLICITANTE"}), 3)
    assert decodificar_token(crear_token(u)) == u
