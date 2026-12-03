"""RF04 (contas a receber), RF05 (baixa) e resumo do painel."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.models import Parcela
from app.schemas import BaixaEntrada, ParcelaListaSaida, ParcelaSaida, ResumoPainel
from app.security import DB, UsuarioAtual
from app.services.parcela_service import (
    FiltroParcela,
    OrdemParcela,
    dar_baixa,
    dias_atraso,
    hoje_sp,
    listar_parcelas,
    resumo_painel,
)

router = APIRouter(prefix="/parcelas", tags=["contas a receber"])


def _para_lista(parcela: Parcela, hoje: date) -> ParcelaListaSaida:
    return ParcelaListaSaida(
        id=parcela.id,
        competencia=parcela.competencia,
        vencimento=parcela.vencimento,
        valor=parcela.valor,
        status=parcela.status,
        data_pagamento=parcela.data_pagamento,
        locacao_id=parcela.locacao_id,
        cliente_id=parcela.locacao.cliente_id,
        cliente_nome=parcela.locacao.cliente.nome,
        dias_atraso=dias_atraso(parcela.vencimento, hoje, parcela.status),
    )


@router.get("", response_model=list[ParcelaListaSaida])
def listar(
    _usuario: UsuarioAtual,
    db: DB,
    filtro: FiltroParcela = FiltroParcela.TODAS,
    limite: Annotated[int, Query(ge=1, le=500)] = 200,
    busca: Annotated[str | None, Query(max_length=100, description="Parte do nome do cliente")] = None,
    ordem: OrdemParcela = OrdemParcela.VENCIMENTO,
) -> list[ParcelaListaSaida]:
    hoje = hoje_sp()
    return [_para_lista(p, hoje) for p in listar_parcelas(db, filtro, hoje, limite, busca, ordem)]


@router.get("/resumo", response_model=ResumoPainel)
def resumo(_usuario: UsuarioAtual, db: DB) -> ResumoPainel:
    return ResumoPainel(**resumo_painel(db, hoje_sp()))


@router.post("/{parcela_id}/baixa", response_model=ParcelaSaida)
def baixa(parcela_id: uuid.UUID, usuario: UsuarioAtual, db: DB, dados: BaixaEntrada | None = None) -> Parcela:
    return dar_baixa(db, parcela_id, usuario, hoje_sp(), dados.data_pagamento if dados else None)
