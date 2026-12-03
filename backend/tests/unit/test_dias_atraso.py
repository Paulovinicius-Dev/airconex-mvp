from datetime import UTC, date, datetime

from app.models import StatusParcela
from app.services.parcela_service import dias_atraso, hoje_sp


def test_parcela_vencida_ha_5_dias():
    assert dias_atraso(date(2026, 11, 28), date(2026, 12, 3)) == 5


def test_vence_hoje_nao_esta_atrasada():
    assert dias_atraso(date(2026, 12, 3), date(2026, 12, 3)) == 0


def test_a_vencer_tem_zero_dias():
    assert dias_atraso(date(2026, 12, 10), date(2026, 12, 3)) == 0


def test_paga_ou_cancelada_nunca_tem_atraso():
    assert dias_atraso(date(2026, 1, 1), date(2026, 12, 3), StatusParcela.PAGA) == 0
    assert dias_atraso(date(2026, 1, 1), date(2026, 12, 3), StatusParcela.CANCELADA) == 0


def test_atraso_atravessando_a_virada_de_ano():
    assert dias_atraso(date(2026, 12, 31), date(2027, 1, 2)) == 2


def test_hoje_usa_fuso_de_sao_paulo():
    # 02:30 UTC de 04/12 ainda é 23:30 de 03/12 em Brasília (UTC-3)
    assert hoje_sp(datetime(2026, 12, 4, 2, 30, tzinfo=UTC)) == date(2026, 12, 3)
    assert hoje_sp(datetime(2026, 12, 4, 3, 0, tzinfo=UTC)) == date(2026, 12, 4)


def test_atraso_com_hoje_no_fuso_local():
    hoje = hoje_sp(datetime(2026, 12, 4, 1, 0, tzinfo=UTC))  # 22h de 03/12 em Brasília
    assert dias_atraso(date(2026, 12, 3), hoje) == 0
