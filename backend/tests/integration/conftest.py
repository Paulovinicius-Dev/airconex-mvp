"""Fixtures dos testes de integração (PostgreSQL real)."""

from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import Perfil, Usuario
from app.security import hash_senha

SENHA_PADRAO = "SenhaDeTeste@123"


@pytest.fixture(scope="session", autouse=True)
def _schema() -> Iterator[None]:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def _limpa_tabelas() -> Iterator[None]:
    yield
    with engine.begin() as conn:
        for tabela in reversed(Base.metadata.sorted_tables):
            conn.execute(tabela.delete())


@pytest.fixture
def db() -> Iterator[Session]:
    sessao = SessionLocal()
    try:
        yield sessao
    finally:
        sessao.close()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def criar_usuario(db: Session) -> Callable[..., Usuario]:
    def _criar(email: str = "maria.ficticia@exemplo.com", perfil: Perfil = Perfil.OPERADOR,
               senha: str = SENHA_PADRAO, ativo: bool = True) -> Usuario:
        usuario = Usuario(nome="Maria Fictícia", email=email, senha_hash=hash_senha(senha),
                          perfil=perfil, ativo=ativo)
        db.add(usuario)
        db.commit()
        return usuario

    return _criar


def _login(client: TestClient, email: str, senha: str = SENHA_PADRAO) -> dict[str, str]:
    resposta = client.post("/auth/login", json={"email": email, "senha": senha})
    assert resposta.status_code == 200, resposta.text
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


@pytest.fixture
def admin(criar_usuario) -> Usuario:
    return criar_usuario(email="admin.ficticio@exemplo.com", perfil=Perfil.ADMIN)


@pytest.fixture
def operador(criar_usuario) -> Usuario:
    return criar_usuario(email="operador.ficticio@exemplo.com", perfil=Perfil.OPERADOR)


@pytest.fixture
def headers_admin(client, admin) -> dict[str, str]:
    return _login(client, admin.email)


@pytest.fixture
def headers_operador(client, operador) -> dict[str, str]:
    return _login(client, operador.email)
