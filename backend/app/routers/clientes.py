"""RF01: cadastro e busca de clientes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from app.models import Cliente
from app.schemas import ClienteEntrada, ClienteSaida, somente_digitos
from app.security import DB, UsuarioAtual

router = APIRouter(prefix="/clientes", tags=["clientes"])


def _escapar_like(texto: str) -> str:
    r"""Trata %, _ e \ como caracteres comuns na busca (sem curingas injetados)."""
    return texto.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


@router.post("", response_model=ClienteSaida, status_code=status.HTTP_201_CREATED)
def criar_cliente(dados: ClienteEntrada, _usuario: UsuarioAtual, db: DB) -> Cliente:
    cliente = Cliente(**dados.model_dump())
    db.add(cliente)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Cliente já cadastrado") from None
    db.refresh(cliente)
    return cliente


@router.get("", response_model=list[ClienteSaida])
def listar_clientes(
    _usuario: UsuarioAtual,
    db: DB,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Cliente]:
    consulta = select(Cliente).where(Cliente.ativo.is_(True))
    if busca and busca.strip():
        termo = f"%{_escapar_like(busca.strip())}%"
        filtros = [Cliente.nome.ilike(termo, escape="\\")]
        digitos = somente_digitos(busca)
        if digitos:
            filtros.append(Cliente.cpf.like(f"{digitos}%"))
        consulta = consulta.where(or_(*filtros))
    return list(db.scalars(consulta.order_by(Cliente.nome).limit(limite)))


@router.get("/{cliente_id}", response_model=ClienteSaida)
def obter_cliente(cliente_id: uuid.UUID, _usuario: UsuarioAtual, db: DB) -> Cliente:
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Cliente não encontrado")
    return cliente
