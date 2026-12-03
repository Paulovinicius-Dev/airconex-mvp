"""Login, usuário atual, troca de senha e cadastro de usuários (admin)."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.models import TentativaLogin, Usuario
from app.schemas import LoginEntrada, TokenSaida, TrocaSenhaEntrada, UsuarioEntrada, UsuarioSaida
from app.security import (
    DB,
    AdminAtual,
    UsuarioAtual,
    criar_token,
    hash_senha,
    verificar_senha,
    verificar_senha_ou_ficticia,
)

router = APIRouter(prefix="/auth", tags=["autenticação"])

CREDENCIAIS_INVALIDAS = "E-mail ou senha inválidos"
MUITAS_TENTATIVAS = "Muitas tentativas de login. Aguarde alguns minutos e tente novamente."


def _falhas_recentes(db: DB, email: str) -> int:
    cfg = get_settings()
    limite = datetime.now(UTC) - timedelta(minutes=cfg.login_janela_minutos)
    consulta = select(func.count()).select_from(TentativaLogin).where(
        TentativaLogin.email == email, TentativaLogin.criado_em >= limite
    )
    return db.scalar(consulta) or 0


@router.post("/login", response_model=TokenSaida)
def login(dados: LoginEntrada, db: DB) -> TokenSaida:
    email = dados.email.lower()

    if _falhas_recentes(db, email) >= get_settings().login_max_tentativas:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=MUITAS_TENTATIVAS)

    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    senha_ok = verificar_senha_ou_ficticia(dados.senha, usuario)
    if not senha_ok or usuario is None or not usuario.ativo:
        db.add(TentativaLogin(email=email))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=CREDENCIAIS_INVALIDAS)

    db.execute(delete(TentativaLogin).where(TentativaLogin.email == email))
    db.commit()
    return TokenSaida(access_token=criar_token(usuario), usuario=UsuarioSaida.model_validate(usuario))


@router.get("/me", response_model=UsuarioSaida)
def me(usuario: UsuarioAtual) -> Usuario:
    return usuario


@router.post("/trocar-senha", status_code=status.HTTP_204_NO_CONTENT)
def trocar_senha(dados: TrocaSenhaEntrada, usuario: UsuarioAtual, db: DB) -> None:
    if not verificar_senha(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Senha atual incorreta")
    usuario.senha_hash = hash_senha(dados.nova_senha)
    usuario.troca_obrigatoria = False
    db.add(usuario)
    db.commit()


@router.post("/usuarios", response_model=UsuarioSaida, status_code=status.HTTP_201_CREATED)
def criar_usuario(dados: UsuarioEntrada, _admin: AdminAtual, db: DB) -> Usuario:
    usuario = Usuario(
        nome=dados.nome,
        email=dados.email.lower(),
        senha_hash=hash_senha(dados.senha),
        perfil=dados.perfil,
        troca_obrigatoria=True,
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="E-mail já cadastrado") from None
    db.refresh(usuario)
    return usuario
