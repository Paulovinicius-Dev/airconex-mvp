"""Modelos ORM (SQLAlchemy 2, estilo tipado)."""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _enum(cls: type[enum.Enum], nome: str) -> Enum:
    """Enum nativo do PostgreSQL gravando o *valor* (minúsculo) de cada membro."""
    return Enum(cls, name=nome, values_callable=lambda membros: [m.value for m in membros])


class Perfil(str, enum.Enum):
    ADMIN = "admin"
    OPERADOR = "operador"


class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    senha_hash: Mapped[str] = mapped_column(String(72))
    perfil: Mapped[Perfil] = mapped_column(_enum(Perfil, "perfil_usuario"), default=Perfil.OPERADOR)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    troca_obrigatoria: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TentativaLogin(Base):
    """Tentativas de login com falha, usadas no bloqueio por e-mail (RNF01)."""

    __tablename__ = "tentativa_login"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Cliente(Base):
    __tablename__ = "cliente"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nome: Mapped[str] = mapped_column(String(120))
    cpf: Mapped[str] = mapped_column(String(11), unique=True)  # só dígitos
    telefone: Mapped[str] = mapped_column(String(16))  # E.164, ex.: +5561999990000
    endereco_entrega: Mapped[str] = mapped_column(String(300))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StatusCilindro(str, enum.Enum):
    DISPONIVEL = "disponivel"
    COM_CLIENTE = "com_cliente"
    EM_RECARGA = "em_recarga"
    MANUTENCAO = "manutencao"


class Cilindro(Base):
    __tablename__ = "cilindro"
    __table_args__ = (
        CheckConstraint("capacidade_m3 > 0", name="ck_cilindro_capacidade_positiva"),
        CheckConstraint("validade_teste > data_teste_hidrostatico", name="ck_cilindro_validade_apos_teste"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    numero_serie: Mapped[str] = mapped_column(String(40), unique=True)
    capacidade_m3: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    data_teste_hidrostatico: Mapped[date] = mapped_column(Date)
    validade_teste: Mapped[date] = mapped_column(Date)
    status: Mapped[StatusCilindro] = mapped_column(
        _enum(StatusCilindro, "status_cilindro"), default=StatusCilindro.DISPONIVEL
    )


class LoteGas(Base):
    __tablename__ = "lote_gas"
    __table_args__ = (
        UniqueConstraint("numero_lote", "fabricante", name="uq_lote_numero_fabricante"),
        CheckConstraint("data_validade > data_envase", name="ck_lote_validade_apos_envase"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    numero_lote: Mapped[str] = mapped_column(String(40))
    fabricante: Mapped[str] = mapped_column(String(120))
    data_envase: Mapped[date] = mapped_column(Date)
    data_validade: Mapped[date] = mapped_column(Date)


class StatusLocacao(str, enum.Enum):
    ATIVA = "ativa"
    DEVOLVIDA = "devolvida"
    CANCELADA = "cancelada"


class Locacao(Base):
    __tablename__ = "locacao"
    __table_args__ = (
        CheckConstraint("valor_mensal > 0", name="ck_locacao_valor_positivo"),
        CheckConstraint("dia_vencimento BETWEEN 1 AND 31", name="ck_locacao_dia_vencimento"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id"), index=True)
    valor_mensal: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    dia_vencimento: Mapped[int] = mapped_column(SmallInteger)
    data_inicio: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date | None] = mapped_column(Date)  # preenchida na devolução
    status: Mapped[StatusLocacao] = mapped_column(
        _enum(StatusLocacao, "status_locacao"), default=StatusLocacao.ATIVA
    )
    criado_por: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    cliente: Mapped[Cliente] = relationship()
    itens: Mapped[list["LocacaoCilindro"]] = relationship(back_populates="locacao", cascade="all, delete-orphan")
    parcelas: Mapped[list["Parcela"]] = relationship(
        back_populates="locacao", cascade="all, delete-orphan", order_by="Parcela.vencimento"
    )


class LocacaoCilindro(Base):
    __tablename__ = "locacao_cilindro"

    locacao_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("locacao.id"), primary_key=True)
    cilindro_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cilindro.id"), primary_key=True)
    lote_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lote_gas.id"))
    data_saida: Mapped[date] = mapped_column(Date)
    data_retorno: Mapped[date | None] = mapped_column(Date)

    locacao: Mapped[Locacao] = relationship(back_populates="itens")
    cilindro: Mapped[Cilindro] = relationship()
    lote: Mapped[LoteGas] = relationship()


class StatusParcela(str, enum.Enum):
    PENDENTE = "pendente"
    PAGA = "paga"
    CANCELADA = "cancelada"


class Parcela(Base):
    __tablename__ = "parcela"
    __table_args__ = (
        UniqueConstraint("locacao_id", "competencia", name="uq_parcela_locacao_competencia"),
        CheckConstraint("valor > 0", name="ck_parcela_valor_positivo"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    locacao_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("locacao.id"), index=True)
    competencia: Mapped[date] = mapped_column(Date)  # 1º dia do mês de referência
    vencimento: Mapped[date] = mapped_column(Date, index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[StatusParcela] = mapped_column(
        _enum(StatusParcela, "status_parcela"), default=StatusParcela.PENDENTE
    )
    data_pagamento: Mapped[date | None] = mapped_column(Date)
    baixado_por: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"))

    locacao: Mapped[Locacao] = relationship(back_populates="parcelas")
