"""Configuração comum: aponta a aplicação para o banco de testes ANTES de importá-la."""

import os

from app.config import Settings, get_settings

_cfg = Settings()
if _cfg.test_database_url:
    os.environ["DATABASE_URL"] = _cfg.test_database_url
# Custo menor só para os testes ficarem rápidos; o padrão da aplicação é 12
# (verificado em tests/unit/test_security.py).
os.environ["BCRYPT_ROUNDS"] = "4"
get_settings.cache_clear()
