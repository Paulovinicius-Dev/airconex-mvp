"""Cálculos de parcelas: datas de vencimento (RF02)."""

import calendar
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.config import get_settings


def hoje_sp() -> date:
    """Data de hoje no fuso de referência (America/Sao_Paulo)."""
    return datetime.now(ZoneInfo(get_settings().timezone)).date()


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
