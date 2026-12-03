from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db


def test_padroes_de_seguranca_da_configuracao():
    campos = Settings.model_fields
    assert campos["jwt_algorithm"].default == "HS256"
    assert campos["jwt_expires_hours"].default == 8
    assert campos["bcrypt_rounds"].default == 12
    assert campos["timezone"].default == "America/Sao_Paulo"


def test_get_settings_e_cacheado():
    assert get_settings() is get_settings()


def test_get_db_entrega_e_fecha_a_sessao():
    gerador = get_db()
    sessao = next(gerador)
    assert isinstance(sessao, Session)
    gerador.close()  # dispara o finally (sessao.close())


def test_url_do_railway_ganha_driver_psycopg():
    for url in ("postgres://u:s@host:5432/db", "postgresql://u:s@host:5432/db"):
        assert Settings(database_url=url).database_url == "postgresql+psycopg://u:s@host:5432/db"
    ja_certa = "postgresql+psycopg://u:s@host:5432/db"
    assert Settings(database_url=ja_certa).database_url == ja_certa
