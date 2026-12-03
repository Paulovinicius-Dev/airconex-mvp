"""Senhas (bcrypt), tokens (JWT) e dependências de autenticação/autorização."""

import re
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Perfil, Usuario

_bearer = HTTPBearer(auto_error=False)

NAO_AUTENTICADO = "Não autenticado"
SEM_PERMISSAO = "Você não tem permissão para esta ação"


# ---------- senhas ----------

def hash_senha(senha: str, rounds: int | None = None) -> str:
    custo = rounds if rounds is not None else get_settings().bcrypt_rounds
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt(rounds=custo)).decode("ascii")


def verificar_senha(senha: str, senha_hash: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode("utf-8"), senha_hash.encode("ascii"))
    except ValueError:
        return False


@lru_cache
def _hash_ficticio() -> str:
    # Usado quando o e-mail não existe, para o tempo de resposta não revelar isso.
    return hash_senha("senha-ficticia-para-tempo-constante")


def verificar_senha_ou_ficticia(senha: str, usuario: Usuario | None) -> bool:
    if usuario is None:
        verificar_senha(senha, _hash_ficticio())
        return False
    return verificar_senha(senha, usuario.senha_hash)


# ---------- JWT ----------

def criar_token(usuario: Usuario) -> str:
    cfg = get_settings()
    agora = datetime.now(UTC)
    payload = {
        "sub": str(usuario.id),
        "perfil": usuario.perfil.value,
        "iat": agora,
        "exp": agora + timedelta(hours=cfg.jwt_expires_hours),
    }
    return jwt.encode(payload, cfg.jwt_secret, algorithm=cfg.jwt_algorithm)


def decodificar_token(token: str) -> dict:
    cfg = get_settings()
    return jwt.decode(token, cfg.jwt_secret, algorithms=[cfg.jwt_algorithm], options={"require": ["sub", "exp"]})


def _erro_401() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=NAO_AUTENTICADO,
        headers={"WWW-Authenticate": "Bearer"},
    )


def usuario_atual(
    credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> Usuario:
    if credenciais is None or credenciais.scheme.lower() != "bearer":
        raise _erro_401()
    try:
        payload = decodificar_token(credenciais.credentials)
        usuario_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise _erro_401() from None
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.ativo:
        raise _erro_401()
    return usuario


def exigir_admin(usuario: Annotated[Usuario, Depends(usuario_atual)]) -> Usuario:
    if usuario.perfil != Perfil.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=SEM_PERMISSAO)
    return usuario


UsuarioAtual = Annotated[Usuario, Depends(usuario_atual)]
AdminAtual = Annotated[Usuario, Depends(exigir_admin)]
DB = Annotated[Session, Depends(get_db)]


# ---------- logs sem dados sensíveis (RNF02) ----------

_RE_JWT = re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]+")
_RE_BEARER = re.compile(r"(?i)bearer\s+\S+")
_RE_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")


def mascarar(texto: str) -> str:
    """Remove tokens e CPFs de um texto antes de ir para o log."""
    texto = _RE_JWT.sub("[token]", texto)
    texto = _RE_BEARER.sub("Bearer [token]", texto)
    return _RE_CPF.sub("[cpf]", texto)
