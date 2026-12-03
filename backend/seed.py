"""Cria as tabelas, os usuários demo (variáveis SEED_*) e dados fictícios de exemplo.

Uso:  python seed.py
Todos os dados criados são FICTÍCIOS. Rodar de novo não duplica registros.
As senhas dos usuários demo NÃO ficam no código: vêm do .env / variáveis de ambiente.

Cenário criado (datas relativas ao dia em que o seed roda):
- 4 clientes: Maria Fictícia, João Exemplo, Carlos Modelo e Lúcia Demonstração;
- Maria: locação antiga com as parcelas já vencidas PAGAS;
- João: locação começando hoje (só parcelas a vencer);
- Carlos e Lúcia: parcela do mês anterior PENDENTE (atrasada);
- 7 cilindros: 4 com clientes, 2 disponíveis e 1 com teste hidrostático vencido.
"""

from datetime import date, timedelta
from decimal import Decimal

from pydantic_settings import BaseSettings
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import Base, SessionLocal, engine
from app.models import Cilindro, Cliente, LoteGas, Perfil, StatusParcela, TentativaLogin, Usuario
from app.security import hash_senha, verificar_senha
from app.services.locacao_service import ItemLocacao, NovaLocacao, registrar_locacao
from app.services.parcela_service import dar_baixa, hoje_sp

# CPFs de teste amplamente usados em exemplos (dígitos verificadores válidos); dados fictícios.
CLIENTES_FICTICIOS = [
    ("Maria Fictícia", "52998224725", "+5561990000001", "SQN 000 Bloco Z Apto 101, Brasília-DF"),
    ("João Exemplo", "11144477735", "+5561990000002", "Rua Imaginária 12, Taguatinga-DF"),
    ("Carlos Modelo", "15350946056", "+5561990000003", "Avenida Inventada 500, Águas Claras-DF"),
    ("Lúcia Demonstração", "39053344705", "+5561990000004", "Quadra Fictícia 7 Casa 3, Ceilândia-DF"),
]


class SeedSettings(BaseSettings):
    model_config = Settings.model_config  # mesmo arquivo .env da aplicação

    seed_admin_nome: str = "Ana Demonstração"
    seed_admin_email: str
    seed_admin_senha: str  # obrigatório, sem valor padrão
    seed_operador_email: str
    seed_operador_senha: str  # obrigatório, sem valor padrão


def garantir_usuario(db: Session, nome: str, email: str, senha: str, perfil: Perfil) -> Usuario:
    """Cria o usuário demo ou, se ele já existe, alinha a senha com a variável de ambiente.

    Assim, trocar SEED_*_SENHA no painel e refazer o deploy passa a valer, e o bloqueio
    de login desse e-mail (tentativas erradas com a senha antiga) é liberado.
    """
    email = email.lower()
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    existia = usuario is not None
    conferia = existia and verificar_senha(senha, usuario.senha_hash)
    if usuario is None:
        usuario = Usuario(nome=nome, email=email, senha_hash=hash_senha(senha), perfil=perfil)
        db.add(usuario)
        db.flush()
        acao = "usuário criado"
    elif not conferia:
        usuario.senha_hash = hash_senha(senha)
        usuario.ativo = True
        db.execute(delete(TentativaLogin).where(TentativaLogin.email == email))
        db.flush()
        acao = "senha sincronizada com o ambiente e bloqueio liberado"
    else:
        acao = "nada a alterar"
    # Diagnóstico apenas com sim/não: nunca imprime a senha nem o hash.
    print(f"[seed] {email}: existia={_sn(existia)}, senha do ambiente conferia={_sn(conferia)}, "
          f"ativo={_sn(usuario.ativo)}, tamanho da senha do ambiente={len(senha)} -> {acao}")
    return usuario


def _sn(valor: bool) -> str:
    return "sim" if valor else "não"


def _primeiro_dia_do_mes_anterior(hoje: date) -> date:
    return (hoje.replace(day=1) - timedelta(days=1)).replace(day=1)


def _cilindro(serie: str, hoje: date, validade: date) -> Cilindro:
    return Cilindro(numero_serie=serie, capacidade_m3=Decimal("1.00"),
                    data_teste_hidrostatico=validade - timedelta(days=5 * 365), validade_teste=validade)


def popular_dominio(db: Session, admin: Usuario, hoje: date) -> None:
    if db.scalar(select(func.count()).select_from(Cliente)):
        print("Dados de exemplo já existem; nada a fazer.")
        return

    maria, joao, carlos, lucia = clientes = [
        Cliente(nome=n, cpf=c, telefone=t, endereco_entrega=e) for n, c, t, e in CLIENTES_FICTICIOS
    ]
    em_dia = hoje + timedelta(days=4 * 365)
    cilindros = [_cilindro(f"CIL-FIC-{i:04d}", hoje, em_dia) for i in range(1, 7)]  # 4 locados + 2 livres
    vencido = _cilindro("CIL-FIC-0099", hoje, hoje - timedelta(days=30))  # RF03: teste vencido
    lote = LoteGas(numero_lote="L-FIC-2026-01", fabricante="Gases Fictícios Ltda",
                   data_envase=hoje - timedelta(days=60), data_validade=hoje + timedelta(days=670))
    db.add_all([*clientes, *cilindros, vencido, lote])
    db.commit()

    mes_anterior = _primeiro_dia_do_mes_anterior(hoje)
    planos = [
        # cliente, cilindro, início, dia de vencimento, valor
        (maria, cilindros[0], hoje - timedelta(days=85), 10, "280.00"),
        (joao, cilindros[1], hoje, hoje.day, "280.00"),
        (carlos, cilindros[2], mes_anterior, 15, "250.00"),  # vence dia 15 do mês anterior -> atrasada
        (lucia, cilindros[3], mes_anterior, 20, "300.00"),   # vence dia 20 do mês anterior -> atrasada
    ]
    locacoes = {}
    for cliente, cilindro, inicio, dia, valor in planos:
        nova = NovaLocacao(cliente_id=cliente.id, valor_mensal=Decimal(valor), dia_vencimento=dia,
                           data_inicio=inicio, duracao_meses=6, itens=[ItemLocacao(cilindro.id, lote.id)])
        locacoes[cliente.nome] = registrar_locacao(db, nova, admin, hoje)

    # Maria pagou em dia tudo o que já venceu (RF05).
    pagas = 0
    for parcela in locacoes[maria.nome].parcelas:
        if parcela.status == StatusParcela.PENDENTE and parcela.vencimento < hoje:
            dar_baixa(db, parcela.id, admin, hoje, data_pagamento=parcela.vencimento)
            pagas += 1

    print(f"Criados {len(clientes)} clientes, {len(cilindros) + 1} cilindros (2 disponíveis, 1 vencido), "
          f"1 lote, 4 locações e {pagas} parcela(s) paga(s) — tudo fictício.")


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
