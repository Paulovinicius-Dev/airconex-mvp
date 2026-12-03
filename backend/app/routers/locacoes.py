"""RF02/RF03: registro e consulta de locações."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Locacao, LocacaoCilindro, StatusLocacao
from app.schemas import (
    DevolucaoEntrada,
    DiaVencimento,
    DuracaoMeses,
    ItemLocacaoSaida,
    LocacaoEntrada,
    LocacaoSaida,
    ParcelaSaida,
    PreviaParcela,
)
from app.security import DB, UsuarioAtual, verificar_senha
from app.services.locacao_service import ItemLocacao, NovaLocacao, devolver_locacao, registrar_locacao
from app.services.parcela_service import calcular_vencimentos, competencia_de, hoje_sp

router = APIRouter(prefix="/locacoes", tags=["locações"])


def para_saida(locacao: Locacao) -> LocacaoSaida:
    return LocacaoSaida(
        id=locacao.id,
        cliente_id=locacao.cliente_id,
        cliente_nome=locacao.cliente.nome,
        valor_mensal=locacao.valor_mensal,
        dia_vencimento=locacao.dia_vencimento,
        data_inicio=locacao.data_inicio,
        data_fim=locacao.data_fim,
        status=locacao.status,
        criado_em=locacao.criado_em,
        cilindros=[
            ItemLocacaoSaida(
                cilindro_id=item.cilindro_id,
                numero_serie=item.cilindro.numero_serie,
                lote_id=item.lote_id,
                numero_lote=item.lote.numero_lote,
                data_saida=item.data_saida,
                data_retorno=item.data_retorno,
            )
            for item in locacao.itens
        ],
        parcelas=[ParcelaSaida.model_validate(p) for p in locacao.parcelas],
    )


def _consulta_completa():
    return select(Locacao).options(
        selectinload(Locacao.cliente),
        selectinload(Locacao.parcelas),
        selectinload(Locacao.itens).selectinload(LocacaoCilindro.cilindro),
        selectinload(Locacao.itens).selectinload(LocacaoCilindro.lote),
    )


def _carregar(db: DB, locacao_id: uuid.UUID) -> Locacao:
    consulta = _consulta_completa().where(Locacao.id == locacao_id).execution_options(populate_existing=True)
    locacao = db.scalar(consulta)
    if locacao is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Locação não encontrada")
    return locacao


@router.get("/previa", response_model=list[PreviaParcela])
def previa_parcelas(
    _usuario: UsuarioAtual,
    dia_vencimento: Annotated[DiaVencimento, Query()],
    duracao_meses: Annotated[DuracaoMeses, Query()],
    valor_mensal: Annotated[Decimal, Query(gt=0, max_digits=10, decimal_places=2)],
    data_inicio: date | None = None,
) -> list[PreviaParcela]:
    """Mostra as parcelas que serão geradas, sem gravar nada (usada na tela Nova locação)."""
    inicio = data_inicio or hoje_sp()
    return [
        PreviaParcela(numero=i, competencia=competencia_de(v), vencimento=v, valor=valor_mensal)
        for i, v in enumerate(calcular_vencimentos(inicio, dia_vencimento, duracao_meses), start=1)
    ]


@router.post("", response_model=LocacaoSaida, status_code=status.HTTP_201_CREATED)
def criar_locacao(dados: LocacaoEntrada, usuario: UsuarioAtual, db: DB) -> LocacaoSaida:
    hoje = hoje_sp()
    nova = NovaLocacao(
        cliente_id=dados.cliente_id,
        valor_mensal=dados.valor_mensal,
        dia_vencimento=dados.dia_vencimento,
        data_inicio=dados.data_inicio or hoje,
        duracao_meses=dados.duracao_meses,
        itens=[ItemLocacao(i.cilindro_id, i.lote_id) for i in dados.itens],
    )
    locacao = registrar_locacao(db, nova, usuario, hoje)
    return para_saida(_carregar(db, locacao.id))


@router.get("", response_model=list[LocacaoSaida])
def listar_locacoes(
    _usuario: UsuarioAtual, db: DB, status_locacao: Annotated[StatusLocacao | None, Query(alias="status")] = None
) -> list[LocacaoSaida]:
    consulta = _consulta_completa().order_by(Locacao.criado_em.desc()).limit(100)
    if status_locacao is not None:
        consulta = consulta.where(Locacao.status == status_locacao)
    return [para_saida(locacao) for locacao in db.scalars(consulta)]


@router.get("/{locacao_id}", response_model=LocacaoSaida)
def obter_locacao(locacao_id: uuid.UUID, _usuario: UsuarioAtual, db: DB) -> LocacaoSaida:
    return para_saida(_carregar(db, locacao_id))


@router.post("/{locacao_id}/devolucao", response_model=LocacaoSaida)
def devolver(locacao_id: uuid.UUID, dados: DevolucaoEntrada, usuario: UsuarioAtual, db: DB) -> LocacaoSaida:
    """RF06: exige que o usuário reconfirme a própria senha."""
    if not verificar_senha(dados.senha, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Senha incorreta. Confirme sua senha para devolver.")
    devolver_locacao(db, locacao_id, hoje_sp())
    return para_saida(_carregar(db, locacao_id))
