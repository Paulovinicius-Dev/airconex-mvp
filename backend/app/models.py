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
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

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
