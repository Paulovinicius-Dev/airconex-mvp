import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import Settings, get_settings
from app.models import Perfil, Usuario
from app.security import criar_token, decodificar_token, hash_senha, mascarar, verificar_senha


def test_custo_bcrypt_padrao_da_aplicacao_e_12():
    assert Settings.model_fields["bcrypt_rounds"].default == 12
    assert hash_senha("qualquer", rounds=12).startswith("$2b$12$")


def test_hash_e_verificacao_de_senha():
    h = hash_senha("Segredo@123")
    assert h != "Segredo@123"
    assert verificar_senha("Segredo@123", h)
    assert not verificar_senha("errada", h)


def test_verificar_senha_com_hash_invalido_retorna_falso():
    assert not verificar_senha("x", "nao-e-um-hash")


def _usuario() -> Usuario:
    return Usuario(id=uuid.uuid4(), nome="Teste", email="t@exemplo.com", senha_hash="x", perfil=Perfil.ADMIN)


def test_token_hs256_expira_em_8_horas():
    usuario = _usuario()
    token = criar_token(usuario)
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    payload = decodificar_token(token)
    assert payload["sub"] == str(usuario.id)
    assert payload["perfil"] == "admin"
    assert payload["exp"] - payload["iat"] == 8 * 3600


def test_token_expirado_e_rejeitado():
    cfg = get_settings()
    vencido = jwt.encode(
        {"sub": "x", "exp": datetime.now(UTC) - timedelta(seconds=1)}, cfg.jwt_secret, algorithm="HS256"
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decodificar_token(vencido)


def test_mascarar_remove_cpf_e_token():
    texto = "Key (cpf)=(529.982.247-25) e 52998224725; Authorization: Bearer abc.def eyJa.eyJb.c1"
    limpo = mascarar(texto)
    assert "529.982.247-25" not in limpo
    assert "52998224725" not in limpo
    assert "abc.def" not in limpo
    assert "eyJa.eyJb.c1" not in limpo
