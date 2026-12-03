"""Schemas Pydantic v2: validação de entrada (com tamanhos máximos) e formato de saída."""

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models import Perfil

Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Senha = Annotated[str, Field(min_length=1, max_length=72)]
SenhaNova = Annotated[str, Field(min_length=8, max_length=72)]


class Saida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- autenticação ----------

class LoginEntrada(BaseModel):
    email: Annotated[EmailStr, Field(max_length=254)]
    senha: Senha


class UsuarioSaida(Saida):
    id: uuid.UUID
    nome: str
    email: str
    perfil: Perfil
    ativo: bool
    troca_obrigatoria: bool


class TokenSaida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioSaida


class UsuarioEntrada(BaseModel):
    nome: Nome
    email: Annotated[EmailStr, Field(max_length=254)]
    senha: SenhaNova
    perfil: Perfil = Perfil.OPERADOR


class TrocaSenhaEntrada(BaseModel):
    senha_atual: Senha
    nova_senha: SenhaNova
