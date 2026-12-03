"""Modelos ORM (SQLAlchemy 2, estilo tipado)."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String, Uuid, func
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
