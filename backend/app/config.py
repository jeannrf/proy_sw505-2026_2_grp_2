"""Configuración de la aplicación leída de variables de entorno (RNF-15, secretos fuera del código)."""

from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

ZONA_HORARIA = ZoneInfo("America/Lima")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://simulif:simulif@localhost:5432/simulif"
    mongo_url: str = "mongodb://simulif:simulif@localhost:27017/?authSource=admin"
    mongo_db: str = "licencias_nosql"

    minio_endpoint: str = "localhost:9000"
    minio_root_user: str = "simulif"
    minio_root_password: str = "simulif"  # noqa: S105 - valor por defecto solo para desarrollo
    minio_secure: bool = False

    jwt_secret: str = "desarrollo-no-usar-en-produccion"  # noqa: S105
    jwt_access_minutes: int = 30
    jwt_refresh_hours: int = 8

    app_base_url: str = "https://localhost"  # se usa en el QR de la licencia
    notificaciones_smtp_habilitado: bool = False  # true: envía los correos simulados a MailHog
    smtp_host: str | None = None
    smtp_port: int = 1025
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
