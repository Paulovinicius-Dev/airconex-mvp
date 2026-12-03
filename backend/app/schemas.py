"""Schemas Pydantic v2: validação de entrada (com tamanhos máximos) e formato de saída."""

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from app.models import Perfil, StatusCilindro, StatusLocacao, StatusParcela

Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Senha = Annotated[str, Field(min_length=1, max_length=72)]
SenhaNova = Annotated[str, Field(min_length=8, max_length=72)]


# ---------- validadores puros (testados em tests/unit) ----------

def somente_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor)


def cpf_valido(cpf: str) -> bool:
    """Valida os dois dígitos verificadores do CPF (aceita com ou sem máscara)."""
    numeros = somente_digitos(cpf)
    if len(numeros) != 11 or numeros == numeros[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(numeros[i]) * (tamanho + 1 - i) for i in range(tamanho))
        digito = (soma * 10) % 11 % 10
        if digito != int(numeros[tamanho]):
            return False
    return True


def _normalizar_cpf(valor: str) -> str:
    if not cpf_valido(valor):
        raise ValueError("CPF inválido")
    return somente_digitos(valor)


_RE_E164 = re.compile(r"^\+[1-9]\d{7,14}$")


def _validar_telefone(valor: str) -> str:
    valor = re.sub(r"[\s()-]", "", valor)
    if not _RE_E164.match(valor):
        raise ValueError("Telefone deve estar no formato internacional E.164, ex.: +5561999990000")
    return valor


CPF = Annotated[str, StringConstraints(max_length=14), AfterValidator(_normalizar_cpf)]
Telefone = Annotated[str, StringConstraints(max_length=20), AfterValidator(_validar_telefone)]
Texto40 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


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


# ---------- clientes ----------

class ClienteEntrada(BaseModel):
    nome: Nome
    cpf: CPF
    telefone: Telefone
    endereco_entrega: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


class ClienteSaida(Saida):
    id: uuid.UUID
    nome: str
    cpf: str
    telefone: str
    endereco_entrega: str
    ativo: bool
    criado_em: datetime


# ---------- cilindros e lotes ----------

class CilindroEntrada(BaseModel):
    numero_serie: Texto40
    capacidade_m3: Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2)]
    data_teste_hidrostatico: date
    validade_teste: date

    @model_validator(mode="after")
    def _validade_depois_do_teste(self):
        if self.validade_teste <= self.data_teste_hidrostatico:
            raise ValueError("A validade do teste deve ser posterior à data do teste hidrostático")
        return self


class CilindroSaida(Saida):
    id: uuid.UUID
    numero_serie: str
    capacidade_m3: Decimal
    data_teste_hidrostatico: date
    validade_teste: date
    status: StatusCilindro
    # RF03: calculados na consulta (o front mostra "⛔ Indisponível")
    disponivel: bool = True
    motivo_indisponivel: str | None = None


class LoteEntrada(BaseModel):
    numero_lote: Texto40
    fabricante: Nome
    data_envase: date
    data_validade: date

    @model_validator(mode="after")
    def _validade_depois_do_envase(self):
        if self.data_validade <= self.data_envase:
            raise ValueError("A data de validade do lote deve ser posterior à data de envase")
        return self


class LoteSaida(Saida):
    id: uuid.UUID
    numero_lote: str
    fabricante: str
    data_envase: date
    data_validade: date


# ---------- locações e parcelas ----------

Dinheiro = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
DiaVencimento = Annotated[int, Field(ge=1, le=31)]
DuracaoMeses = Annotated[int, Field(ge=1, le=60)]


class ItemLocacaoEntrada(BaseModel):
    cilindro_id: uuid.UUID
    lote_id: uuid.UUID


class LocacaoEntrada(BaseModel):
    cliente_id: uuid.UUID
    valor_mensal: Dinheiro
    dia_vencimento: DiaVencimento
    duracao_meses: DuracaoMeses
    data_inicio: date | None = None  # padrão: hoje (America/Sao_Paulo)
    itens: Annotated[list[ItemLocacaoEntrada], Field(min_length=1, max_length=10)]


class ParcelaSaida(Saida):
    id: uuid.UUID
    competencia: date
    vencimento: date
    valor: Decimal
    status: StatusParcela
    data_pagamento: date | None


class ItemLocacaoSaida(BaseModel):
    cilindro_id: uuid.UUID
    numero_serie: str
    lote_id: uuid.UUID
    numero_lote: str
    data_saida: date
    data_retorno: date | None


class LocacaoSaida(BaseModel):
    id: uuid.UUID
    cliente_id: uuid.UUID
    cliente_nome: str
    valor_mensal: Decimal
    dia_vencimento: int
    data_inicio: date
    data_fim: date | None
    status: StatusLocacao
    criado_em: datetime
    cilindros: list[ItemLocacaoSaida]
    parcelas: list[ParcelaSaida]


class PreviaParcela(BaseModel):
    numero: int
    competencia: date
    vencimento: date
    valor: Decimal


class ParcelaListaSaida(ParcelaSaida):
    locacao_id: uuid.UUID
    cliente_id: uuid.UUID
    cliente_nome: str
    dias_atraso: int


class BaixaEntrada(BaseModel):
    data_pagamento: date | None = None  # padrão: hoje (America/Sao_Paulo)


class ResumoPainel(BaseModel):
    parcelas_atrasadas: int
    valor_atrasado: Decimal
    vencem_na_semana: int
    cilindros_com_clientes: int


class DevolucaoEntrada(BaseModel):
    senha: Senha
