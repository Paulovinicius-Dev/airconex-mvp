"""Fixtures dos testes de integração (PostgreSQL real)."""

from collections.abc import Callable, Iterator
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import Cilindro, Cliente, LoteGas, Perfil, StatusCilindro, Usuario
from app.security import hash_senha
from app.services.parcela_service import hoje_sp
from tests.fabricas import gerar_cpf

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


# ---------- fábricas de domínio (dados fictícios) ----------

@pytest.fixture
def hoje() -> date:
    return hoje_sp()


@pytest.fixture
def criar_cliente(db: Session) -> Callable[..., Cliente]:
    contador = iter(range(1, 10_000))

    def _criar(nome: str = "Maria Fictícia") -> Cliente:
        n = next(contador)
        cliente = Cliente(nome=f"{nome} {n}", cpf=gerar_cpf(200_000_000 + n), telefone="+5561999990000",
                          endereco_entrega="Quadra Fictícia 10, Casa 1, Brasília-DF")
        db.add(cliente)
        db.commit()
        return cliente

    return _criar


@pytest.fixture
def criar_cilindro(db: Session, hoje: date) -> Callable[..., Cilindro]:
    contador = iter(range(1, 10_000))

    def _criar(validade_teste: date | None = None,
               status: StatusCilindro = StatusCilindro.DISPONIVEL) -> Cilindro:
        validade = validade_teste or hoje + timedelta(days=365)
        cilindro = Cilindro(numero_serie=f"CIL-FIC-{next(contador):04d}", capacidade_m3=Decimal("1.00"),
                            data_teste_hidrostatico=validade - timedelta(days=5 * 365),
                            validade_teste=validade, status=status)
        db.add(cilindro)
        db.commit()
        return cilindro

    return _criar


@pytest.fixture
def criar_lote(db: Session, hoje: date) -> Callable[..., LoteGas]:
    contador = iter(range(1, 10_000))

    def _criar(data_validade: date | None = None) -> LoteGas:
        validade = data_validade or hoje + timedelta(days=365)
        lote = LoteGas(numero_lote=f"L-FIC-{next(contador):03d}", fabricante="Gases Fictícios Ltda",
                       data_envase=validade - timedelta(days=730), data_validade=validade)
        db.add(lote)
        db.commit()
        return lote

    return _criar
