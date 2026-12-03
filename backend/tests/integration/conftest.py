"""Pruebas de integración contra PostgreSQL, MongoDB y MinIO reales.

Requieren los servicios levantados (`make dev`) y se ejecutan con `make test-integracion`.
Si los servicios no responden, las pruebas se omiten en lugar de fallar.
"""

import os
import random
from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.datos.db import get_engine
from app.datos.mongo import get_mongo
from app.documentos.almacenamiento import get_minio

PASSWORD_SEMILLA = "Simulif2026!"
PDF = b"%PDF-1.4\n% documento de prueba\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


E2E_URL = os.environ.get("SIMULIF_E2E_URL")  # p. ej. https://localhost (sistema desplegado con `make up`)


def _servicios_disponibles() -> str | None:
    try:
        if E2E_URL:
            httpx.get(f"{E2E_URL}/api/health", verify=False, timeout=5).raise_for_status()  # noqa: S501
            return None
        with get_engine().connect() as c:
            c.execute(text("SELECT 1"))
        get_mongo().command("ping")
        get_minio().bucket_exists("expedientes")
    except Exception as exc:  # noqa: BLE001
        return f"Servicios no disponibles ({type(exc).__name__}). Levante `make dev`."
    return None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    motivo = _servicios_disponibles()
    for item in items:
        item.add_marker(pytest.mark.integracion)
        if motivo:
            item.add_marker(pytest.mark.skip(reason=motivo))


@pytest.fixture(scope="session")
def client() -> TestClient | httpx.Client:
    if E2E_URL:  # se prueba el sistema real a través de Nginx (TLS autofirmado)
        return httpx.Client(base_url=E2E_URL, verify=False, timeout=30)  # noqa: S501
    from app.main import app

    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="session")
def login(client: TestClient) -> Callable[..., dict[str, str]]:
    def _login(correo: str, password: str = PASSWORD_SEMILLA) -> dict[str, str]:
        r = client.post("/api/v1/auth/login", json={"correo": correo, "password": password})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _login


def dni_aleatorio() -> str:
    while True:
        dni = f"{random.randint(10_000_000, 99_999_999)}"  # noqa: S311 - datos de prueba
        if not dni.endswith("000"):
            return dni


@pytest.fixture
def nuevo_solicitante(client: TestClient) -> Callable[[], tuple[dict[str, str], str, str]]:
    """Registra un solicitante persona natural y devuelve (cabeceras, dni, correo)."""

    def _crear() -> tuple[dict[str, str], str, str]:
        dni = dni_aleatorio()
        correo = f"sol{dni}@prueba.pe"
        r = client.post(
            "/api/v1/solicitantes",
            json={"tipo_persona": "NATURAL", "numero_documento": dni, "correo": correo, "password": "Clave12345"},
        )
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}, dni, correo

    return _crear


@pytest.fixture(scope="session")
def catalogo(client: TestClient) -> dict[str, dict[str, int]]:
    datos = client.get("/api/v1/catalogos").json()
    return {
        "actividad": {a["codigo_ciiu"]: a["id_actividad"] for a in datos["actividades"]},
        "zona": {z["codigo"]: z["id_zona"] for z in datos["zonas"]},
        "procedimiento": {p["codigo"]: p["id_procedimiento"] for p in datos["procedimientos"]},
    }
