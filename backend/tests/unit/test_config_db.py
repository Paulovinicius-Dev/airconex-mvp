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
