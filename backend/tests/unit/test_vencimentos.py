from datetime import date

import pytest

from app.services.parcela_service import calcular_vencimentos, competencia_de, dia_no_mes


def test_dia_10_gera_parcelas_mensais_no_dia_10():
    assert calcular_vencimentos(date(2026, 3, 5), 10, 6) == [
        date(2026, 3, 10), date(2026, 4, 10), date(2026, 5, 10),
        date(2026, 6, 10), date(2026, 7, 10), date(2026, 8, 10),
    ]


def test_inicio_depois_do_dia_comeca_no_mes_seguinte():
    assert calcular_vencimentos(date(2026, 3, 15), 10, 2) == [date(2026, 4, 10), date(2026, 5, 10)]


def test_inicio_no_proprio_dia_vence_no_mesmo_dia():
    assert calcular_vencimentos(date(2026, 3, 10), 10, 1) == [date(2026, 3, 10)]


def test_dia_31_em_fevereiro_usa_ultimo_dia_do_mes():
    assert calcular_vencimentos(date(2026, 1, 31), 31, 4) == [
        date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30),
    ]


def test_dia_31_em_fevereiro_de_ano_bissexto():
    assert calcular_vencimentos(date(2028, 2, 1), 31, 1) == [date(2028, 2, 29)]


def test_dia_30_nao_acumula_erro_depois_de_fevereiro():
    datas = calcular_vencimentos(date(2027, 1, 1), 30, 3)
    assert datas == [date(2027, 1, 30), date(2027, 2, 28), date(2027, 3, 30)]


def test_virada_de_ano():
    assert calcular_vencimentos(date(2026, 11, 20), 5, 4) == [
        date(2026, 12, 5), date(2027, 1, 5), date(2027, 2, 5), date(2027, 3, 5),
    ]


def test_inicio_em_dezembro_apos_o_dia_vai_para_janeiro():
    assert calcular_vencimentos(date(2026, 12, 31), 10, 1) == [date(2027, 1, 10)]


def test_dia_no_mes_e_competencia():
    assert dia_no_mes(2026, 2, 31) == date(2026, 2, 28)
    assert competencia_de(date(2026, 2, 28)) == date(2026, 2, 1)


@pytest.mark.parametrize("dia, qtd", [(0, 1), (32, 1), (10, 0)])
def test_parametros_invalidos(dia, qtd):
    with pytest.raises(ValueError):
        calcular_vencimentos(date(2026, 1, 1), dia, qtd)
