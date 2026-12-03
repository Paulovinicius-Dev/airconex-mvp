"""Configuração lida de variáveis de ambiente (arquivo .env em desenvolvimento)."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env fica na raiz do repositório (um nível acima de backend/)
_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://airconex:airconex@localhost:5432/airconex"
    test_database_url: str | None = None
    jwt_secret: str = "dev-apenas-local-troque-no-env"
    jwt_algorithm: str = "HS256"
    jwt_expires_hours: int = 8
    bcrypt_rounds: int = 12
    cors_origin: str = "http://localhost:5173"
    timezone: str = "America/Sao_Paulo"

    # Bloqueio de login (RNF01)
    login_max_tentativas: int = 5
    login_janela_minutos: int = 15

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _usar_driver_psycopg(cls, valor: str | None) -> str | None:
        """Railway/Heroku entregam postgres:// ou postgresql://; o SQLAlchemy precisa do driver psycopg 3."""
        if valor and valor.startswith(("postgres://", "postgresql://")):
            return "postgresql+psycopg://" + valor.split("://", 1)[1]
        return valor


@lru_cache
def get_settings() -> Settings:
    return Settings()
