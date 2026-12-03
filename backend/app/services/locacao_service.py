"""Registro de locação (RF02), bloqueio de cilindros inadequados (RF03) e devolução (RF06)."""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Cilindro,
    Cliente,
    Locacao,
    LocacaoCilindro,
    LoteGas,
    Parcela,
    StatusCilindro,
    StatusLocacao,
    StatusParcela,
    Usuario,
)
from app.services import ErroNegocio
from app.services.parcela_service import calcular_vencimentos, competencia_de

_DESCRICAO_STATUS = {
    StatusCilindro.EM_RECARGA: "em recarga",
    StatusCilindro.MANUTENCAO: "em manutenção",
}


def _br(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def motivo_bloqueio_cilindro(
    cilindro: Cilindro, hoje: date, lote: LoteGas | None = None
) -> str | None:
    """RF03: devolve o motivo pelo qual o cilindro não pode sair, ou None se estiver liberado.

    O teste hidrostático e o lote valem até o próprio dia da validade (inclusive).
    """
    serie = cilindro.numero_serie
    if cilindro.status == StatusCilindro.COM_CLIENTE:
        return f"O cilindro {serie} já está com um cliente."
    if cilindro.status != StatusCilindro.DISPONIVEL:
        return f"O cilindro {serie} não está disponível ({_DESCRICAO_STATUS[cilindro.status]})."
    if cilindro.validade_teste < hoje:
        return f"O cilindro {serie} está com o teste hidrostático vencido desde {_br(cilindro.validade_teste)}."
    if lote is not None and lote.data_validade < hoje:
        return f"O lote de gás {lote.numero_lote} está vencido desde {_br(lote.data_validade)}."
    return None


@dataclass(frozen=True)
class ItemLocacao:
    cilindro_id: uuid.UUID
    lote_id: uuid.UUID


@dataclass(frozen=True)
class NovaLocacao:
    cliente_id: uuid.UUID
    valor_mensal: Decimal
    dia_vencimento: int
    data_inicio: date
    duracao_meses: int
    itens: list[ItemLocacao]


def registrar_locacao(db: Session, dados: NovaLocacao, usuario: Usuario, hoje: date) -> Locacao:
    """Cria locação, itens e parcelas e marca os cilindros como com_cliente, numa única transação.

    Se qualquer regra falhar, nada é gravado.
    """
    try:
        cliente = db.get(Cliente, dados.cliente_id)
        if cliente is None or not cliente.ativo:
            raise ErroNegocio("Cliente não encontrado.", status_code=404)

        ids_cilindros = [item.cilindro_id for item in dados.itens]
        if len(set(ids_cilindros)) != len(ids_cilindros):
            raise ErroNegocio("O mesmo cilindro foi informado mais de uma vez.")

        # FOR UPDATE: impede que duas locações simultâneas peguem o mesmo cilindro.
        cilindros = {
            c.id: c
            for c in db.scalars(select(Cilindro).where(Cilindro.id.in_(ids_cilindros)).with_for_update())
        }
        verificados: list[tuple[Cilindro, LoteGas]] = []
        for item in dados.itens:
            cilindro = cilindros.get(item.cilindro_id)
            if cilindro is None:
                raise ErroNegocio("Cilindro não encontrado.", status_code=404)
            lote = db.get(LoteGas, item.lote_id)
            if lote is None:
                raise ErroNegocio("Lote de gás não encontrado.", status_code=404)
            motivo = motivo_bloqueio_cilindro(cilindro, hoje, lote)
            if motivo:
                raise ErroNegocio(motivo)
            verificados.append((cilindro, lote))

        locacao = Locacao(
            cliente_id=cliente.id,
            valor_mensal=dados.valor_mensal,
            dia_vencimento=dados.dia_vencimento,
            data_inicio=dados.data_inicio,
            criado_por=usuario.id,
        )
        db.add(locacao)

        for cilindro, lote in verificados:
            cilindro.status = StatusCilindro.COM_CLIENTE
            locacao.itens.append(LocacaoCilindro(cilindro=cilindro, lote=lote, data_saida=hoje))

        for vencimento in calcular_vencimentos(dados.data_inicio, dados.dia_vencimento, dados.duracao_meses):
            locacao.parcelas.append(
                Parcela(competencia=competencia_de(vencimento), vencimento=vencimento, valor=dados.valor_mensal)
            )

        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(locacao)
    return locacao


def devolver_locacao(db: Session, locacao_id: uuid.UUID, hoje: date) -> Locacao:
    """RF06: encerra a locação.

    - status -> devolvida e data_fim = hoje;
    - parcelas pendentes com vencimento futuro -> canceladas (as já vencidas continuam devidas);
    - parcelas pagas não são alteradas;
    - cilindros -> em_recarga, com data_retorno = hoje.
    A reconfirmação de senha é feita na rota, antes de chamar este serviço.
    """
    try:
        locacao = db.scalar(select(Locacao).where(Locacao.id == locacao_id).with_for_update())
        if locacao is None:
            raise ErroNegocio("Locação não encontrada.", status_code=404)
        if locacao.status != StatusLocacao.ATIVA:
            raise ErroNegocio("Só é possível devolver uma locação ativa.", status_code=409)

        locacao.status = StatusLocacao.DEVOLVIDA
        locacao.data_fim = hoje
        # Trava as parcelas para não sobrescrever uma baixa (RF05) feita ao mesmo tempo.
        parcelas = db.scalars(select(Parcela).where(Parcela.locacao_id == locacao.id).with_for_update())
        for parcela in parcelas:
            if parcela.status == StatusParcela.PENDENTE and parcela.vencimento > hoje:
                parcela.status = StatusParcela.CANCELADA
        for item in locacao.itens:
            item.data_retorno = hoje
            item.cilindro.status = StatusCilindro.EM_RECARGA
        db.commit()
    except Exception:
        db.rollback()
        raise
    return locacao
