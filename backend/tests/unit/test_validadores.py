import pytest
from pydantic import ValidationError

from app.schemas import CilindroEntrada, ClienteEntrada, LoteEntrada, cpf_valido
from tests.fabricas import cliente_payload, gerar_cpf


@pytest.mark.parametrize("cpf", ["529.982.247-25", "52998224725", gerar_cpf(1), gerar_cpf(987654321)])
def test_cpf_valido(cpf):
    assert cpf_valido(cpf)


@pytest.mark.parametrize(
    "cpf",
    ["529.982.247-24", "52998224735", "111.111.111-11", "00000000000", "123", "", "abc.def.ghi-jk", "529982247250"],
)
def test_cpf_invalido(cpf):
    assert not cpf_valido(cpf)


def test_cliente_normaliza_cpf_e_telefone():
    cliente = ClienteEntrada(**cliente_payload(cpf="529.982.247-25", telefone="+55 (61) 99999-0000"))
    assert cliente.cpf == "52998224725"
    assert cliente.telefone == "+5561999990000"


def test_cliente_cpf_invalido_mensagem_em_portugues():
    with pytest.raises(ValidationError, match="CPF inválido"):
        ClienteEntrada(**cliente_payload(cpf="529.982.247-24"))


@pytest.mark.parametrize("telefone", ["61999990000", "+0561999990000", "+55abc", "+1234"])
def test_telefone_fora_do_e164(telefone):
    with pytest.raises(ValidationError, match="E.164"):
        ClienteEntrada(**cliente_payload(telefone=telefone))


def test_tamanho_maximo_do_endereco():
    with pytest.raises(ValidationError):
        ClienteEntrada(**cliente_payload(endereco_entrega="x" * 301))


def test_cilindro_validade_deve_ser_posterior_ao_teste():
    with pytest.raises(ValidationError, match="posterior"):
        CilindroEntrada(numero_serie="CIL-1", capacidade_m3="1.0",
                        data_teste_hidrostatico="2026-01-10", validade_teste="2026-01-10")


def test_lote_validade_deve_ser_posterior_ao_envase():
    with pytest.raises(ValidationError, match="posterior"):
        LoteEntrada(numero_lote="L1", fabricante="Gases Fictícios", data_envase="2026-02-01",
                    data_validade="2026-01-01")
