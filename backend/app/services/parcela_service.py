"""Parcelas: vencimentos (RF02), listagem com atraso (RF04) e baixa (RF05)."""

import calendar
import enum
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models import Cilindro, Cliente, Locacao, Parcela, StatusCilindro, StatusParcela, Usuario
from app.services import ErroNegocio, escapar_like


def hoje_sp(agora: datetime | None = None) -> date:
    """Data de hoje no fuso de referência (America/Sao_Paulo).

    Às 23h de Brasília já é o dia seguinte em UTC; por isso a data vem sempre do fuso local.
    """
    agora = agora or datetime.now(UTC)
    return agora.astimezone(ZoneInfo(get_settings().timezone)).date()


def dia_no_mes(ano: int, mes: int, dia: int) -> date:
    """Data com o dia pedido ou, se o mês não tiver esse dia, o último dia do mês."""
    ultimo = calendar.monthrange(ano, mes)[1]
    return date(ano, mes, min(dia, ultimo))


def _somar_meses(ano: int, mes: int, meses: int) -> tuple[int, int]:
    total = ano * 12 + (mes - 1) + meses
    return total // 12, total % 12 + 1


def calcular_vencimentos(data_inicio: date, dia_vencimento: int, quantidade: int) -> list[date]:
    """Vencimentos mensais no mesmo dia, a partir do primeiro que não seja anterior ao início.

    Ex.: início 15/01, dia 10 -> 10/02, 10/03, ...; início 05/01, dia 10 -> 10/01, 10/02, ...
    Dia 31 em fevereiro vira 28 (ou 29 em ano bissexto).
    """
    if not 1 <= dia_vencimento <= 31:
        raise ValueError("dia_vencimento deve estar entre 1 e 31")
    if quantidade < 1:
        raise ValueError("quantidade deve ser pelo menos 1")

    ano, mes = data_inicio.year, data_inicio.month
    if dia_no_mes(ano, mes, dia_vencimento) < data_inicio:
        ano, mes = _somar_meses(ano, mes, 1)

    vencimentos = []
    for i in range(quantidade):
        a, m = _somar_meses(ano, mes, i)
        vencimentos.append(dia_no_mes(a, m, dia_vencimento))
    return vencimentos


def competencia_de(vencimento: date) -> date:
    return vencimento.replace(day=1)


# ---------- RF04: atraso e filtros ----------

class FiltroParcela(str, enum.Enum):
    TODAS = "todas"
    ATRASADAS = "atrasadas"
    A_VENCER = "a_vencer"
    PAGAS = "pagas"


def dias_atraso(vencimento: date, hoje: date, status: StatusParcela = StatusParcela.PENDENTE) -> int:
    """Dias corridos de atraso de uma parcela pendente; 0 se paga, cancelada ou ainda não vencida."""
    if status != StatusParcela.PENDENTE:
        return 0
    return max(0, (hoje - vencimento).days)


class OrdemParcela(str, enum.Enum):
    VENCIMENTO = "vencimento"  # padrão de cada aba
    ATRASO = "atraso"          # maior atraso primeiro (Rodada 1 da validação)


def listar_parcelas(db: Session, filtro: FiltroParcela, hoje: date, limite: int = 200,
                    busca: str | None = None, ordem: OrdemParcela = OrdemParcela.VENCIMENTO) -> list[Parcela]:
    consulta = (
        select(Parcela)
        .join(Parcela.locacao)
        .join(Locacao.cliente)
        .options(joinedload(Parcela.locacao).joinedload(Locacao.cliente))
    )
    if busca and busca.strip():
        consulta = consulta.where(Cliente.nome.ilike(f"%{escapar_like(busca.strip())}%", escape="\\"))
    pendente = Parcela.status == StatusParcela.PENDENTE
    if filtro == FiltroParcela.ATRASADAS:
        consulta = consulta.where(pendente, Parcela.vencimento < hoje)
    elif filtro == FiltroParcela.A_VENCER:
        consulta = consulta.where(pendente, Parcela.vencimento >= hoje)
    elif filtro == FiltroParcela.PAGAS:
        consulta = consulta.where(Parcela.status == StatusParcela.PAGA)
    if ordem == OrdemParcela.ATRASO:
        # atrasadas primeiro; entre elas, a de vencimento mais antigo (= maior atraso)
        atrasada = case((pendente & (Parcela.vencimento < hoje), 0), else_=1)
        criterios = (atrasada, Parcela.vencimento)
    elif filtro == FiltroParcela.PAGAS:
        criterios = (Parcela.data_pagamento.desc(),)
    else:
        criterios = (Parcela.vencimento,)
    return list(db.scalars(consulta.order_by(*criterios, Parcela.id).limit(limite)))


def resumo_painel(db: Session, hoje: date) -> dict:
    pendente = Parcela.status == StatusParcela.PENDENTE
    qtd_atrasadas, valor_atrasadas = db.execute(
        select(func.count(), func.coalesce(func.sum(Parcela.valor), 0)).where(pendente, Parcela.vencimento < hoje)
    ).one()
    vencem_semana = db.scalar(
        select(func.count()).where(pendente, Parcela.vencimento.between(hoje, hoje + timedelta(days=6)))
    )
    com_cliente = db.scalar(
        select(func.count()).select_from(Cilindro).where(Cilindro.status == StatusCilindro.COM_CLIENTE)
    )
    return {
        "parcelas_atrasadas": qtd_atrasadas,
        "valor_atrasado": Decimal(valor_atrasadas),
        "vencem_na_semana": vencem_semana,
        "cilindros_com_clientes": com_cliente,
    }


# ---------- RF05: baixa ----------

def dar_baixa(db: Session, parcela_id: uuid.UUID, usuario: Usuario, hoje: date,
              data_pagamento: date | None = None) -> Parcela:
    """Marca a parcela pendente como paga, gravando data e usuário. Paga/cancelada não recebe nova baixa."""
    try:
        parcela = db.scalar(select(Parcela).where(Parcela.id == parcela_id).with_for_update())
        if parcela is None:
            raise ErroNegocio("Parcela não encontrada.", status_code=404)
        if parcela.status == StatusParcela.PAGA:
            raise ErroNegocio("Esta parcela já foi paga e não pode receber nova baixa.", status_code=409)
        if parcela.status == StatusParcela.CANCELADA:
            raise ErroNegocio("Parcela cancelada não pode receber baixa.", status_code=409)
        pagamento = data_pagamento or hoje
        if pagamento > hoje:
            raise ErroNegocio("A data de pagamento não pode ser futura.")
        parcela.status = StatusParcela.PAGA
        parcela.data_pagamento = pagamento
        parcela.baixado_por = usuario.id
        db.commit()
    except Exception:
        db.rollback()
        raise
    return parcela
