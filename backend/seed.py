"""Cria as tabelas, os usuários demo (variáveis SEED_*) e dados fictícios de exemplo.

Uso:  python seed.py
Todos os dados criados são FICTÍCIOS. Rodar de novo não duplica registros.
"""

from datetime import date, timedelta
from decimal import Decimal

from pydantic_settings import BaseSettings
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import Base, SessionLocal, engine
from app.models import Cilindro, Cliente, LoteGas, Perfil, StatusCilindro, Usuario
from app.security import hash_senha
from app.services.locacao_service import ItemLocacao, NovaLocacao, registrar_locacao
from app.services.parcela_service import hoje_sp

# CPFs de teste amplamente usados em exemplos (dígitos verificadores válidos); dados fictícios.
CLIENTES_FICTICIOS = [
    ("Maria Fictícia da Silva", "52998224725", "+5561990000001", "SQN 000 Bloco Z Apto 101, Brasília-DF"),
    ("João Exemplo Souza", "11144477735", "+5561990000002", "Rua Imaginária 12, Taguatinga-DF"),
    ("Ana Teste Oliveira", "39053344705", "+5561990000003", "Quadra Fictícia 7 Casa 3, Ceilândia-DF"),
    ("Carlos Demo Pereira", "15350946056", "+5561990000004", "Avenida Inventada 500, Águas Claras-DF"),
]


class SeedSettings(BaseSettings):
    model_config = Settings.model_config  # mesmo arquivo .env da aplicação

    seed_admin_nome: str = "Ana Demonstração"
    seed_admin_email: str
    seed_admin_senha: str
    seed_operador_email: str
    seed_operador_senha: str


def garantir_usuario(db: Session, nome: str, email: str, senha: str, perfil: Perfil) -> Usuario:
    email = email.lower()
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario is None:
        usuario = Usuario(nome=nome, email=email, senha_hash=hash_senha(senha), perfil=perfil)
        db.add(usuario)
        db.flush()
        print(f"Usuário criado: {email} ({perfil.value})")
    return usuario


def popular_dominio(db: Session, admin: Usuario, hoje: date) -> None:
    if db.scalar(select(func.count()).select_from(Cliente)):
        print("Dados de exemplo já existem; nada a fazer.")
        return

    clientes = [Cliente(nome=n, cpf=c, telefone=t, endereco_entrega=e) for n, c, t, e in CLIENTES_FICTICIOS]
    cilindros = [
        Cilindro(numero_serie=f"CIL-FIC-{i:04d}", capacidade_m3=Decimal("1.00"),
                 data_teste_hidrostatico=hoje - timedelta(days=365), validade_teste=hoje + timedelta(days=4 * 365))
        for i in range(1, 6)
    ]
    cilindros.append(Cilindro(numero_serie="CIL-FIC-0099", capacidade_m3=Decimal("1.00"),
                              data_teste_hidrostatico=hoje - timedelta(days=5 * 365 + 30),
                              validade_teste=hoje - timedelta(days=30)))  # teste vencido (RF03)
    cilindros.append(Cilindro(numero_serie="CIL-FIC-0098", capacidade_m3=Decimal("0.50"),
                              data_teste_hidrostatico=hoje - timedelta(days=100),
                              validade_teste=hoje + timedelta(days=1700), status=StatusCilindro.MANUTENCAO))
    lote = LoteGas(numero_lote="L-FIC-2026-01", fabricante="Gases Fictícios Ltda",
                   data_envase=hoje - timedelta(days=60), data_validade=hoje + timedelta(days=670))
    db.add_all([*clientes, *cilindros, lote])
    db.commit()

    # Uma locação antiga (com parcelas atrasadas) e uma recente.
    for cliente, cilindro, inicio, dia in [
        (clientes[0], cilindros[0], hoje - timedelta(days=75), 10),
        (clientes[1], cilindros[1], hoje - timedelta(days=5), hoje.day),
    ]:
        nova = NovaLocacao(cliente_id=cliente.id, valor_mensal=Decimal("280.00"), dia_vencimento=dia,
                           data_inicio=inicio, duracao_meses=6, itens=[ItemLocacao(cilindro.id, lote.id)])
        registrar_locacao(db, nova, admin, hoje)
    print(f"Criados {len(clientes)} clientes, {len(cilindros)} cilindros, 1 lote e 2 locações (fictícios).")


def popular(db: Session, cfg: SeedSettings) -> None:
    admin = garantir_usuario(db, cfg.seed_admin_nome, cfg.seed_admin_email, cfg.seed_admin_senha, Perfil.ADMIN)
    garantir_usuario(db, "Otávio Operador Fictício", cfg.seed_operador_email, cfg.seed_operador_senha,
                     Perfil.OPERADOR)
    db.commit()
    popular_dominio(db, admin, hoje_sp())


def main() -> None:
    cfg = SeedSettings()
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        popular(db, cfg)
        db.commit()
    print("Seed concluído (dados fictícios).")


if __name__ == "__main__":
    main()
