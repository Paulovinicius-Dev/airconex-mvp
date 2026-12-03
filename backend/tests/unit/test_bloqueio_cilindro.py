from datetime import date
from decimal import Decimal

import pytest

from app.models import Cilindro, LoteGas, StatusCilindro
from app.services.locacao_service import motivo_bloqueio_cilindro

HOJE = date(2026, 12, 3)


def _cilindro(validade=date(2027, 12, 3), status=StatusCilindro.DISPONIVEL) -> Cilindro:
    return Cilindro(numero_serie="CIL-FIC-0001", capacidade_m3=Decimal("1"),
                    data_teste_hidrostatico=date(2022, 12, 3), validade_teste=validade, status=status)


def _lote(validade=date(2027, 6, 1)) -> LoteGas:
    return LoteGas(numero_lote="L-FIC-001", fabricante="Gases Fictícios", data_envase=date(2025, 6, 1),
                   data_validade=validade)


def test_cilindro_e_lote_em_dia_liberados():
    assert motivo_bloqueio_cilindro(_cilindro(), HOJE, _lote()) is None


def test_validade_no_proprio_dia_ainda_vale():
    assert motivo_bloqueio_cilindro(_cilindro(validade=HOJE), HOJE, _lote(validade=HOJE)) is None


def test_teste_hidrostatico_vencido():
    motivo = motivo_bloqueio_cilindro(_cilindro(validade=date(2026, 12, 2)), HOJE, _lote())
    assert motivo == "O cilindro CIL-FIC-0001 está com o teste hidrostático vencido desde 02/12/2026."


def test_lote_vencido():
    motivo = motivo_bloqueio_cilindro(_cilindro(), HOJE, _lote(validade=date(2026, 11, 30)))
    assert motivo == "O lote de gás L-FIC-001 está vencido desde 30/11/2026."


def test_cilindro_ja_com_cliente():
    motivo = motivo_bloqueio_cilindro(_cilindro(status=StatusCilindro.COM_CLIENTE), HOJE, _lote())
    assert motivo == "O cilindro CIL-FIC-0001 já está com um cliente."


@pytest.mark.parametrize("status, texto", [(StatusCilindro.EM_RECARGA, "em recarga"),
                                           (StatusCilindro.MANUTENCAO, "em manutenção")])
def test_cilindro_em_recarga_ou_manutencao(status, texto):
    assert texto in motivo_bloqueio_cilindro(_cilindro(status=status), HOJE)


def test_sem_lote_avalia_apenas_o_cilindro():
    assert motivo_bloqueio_cilindro(_cilindro(), HOJE) is None
