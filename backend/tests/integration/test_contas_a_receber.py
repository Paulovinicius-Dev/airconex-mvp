from datetime import date, timedelta

from sqlalchemy import select

from app.models import Cilindro, LocacaoCilindro, Parcela, StatusCilindro, StatusParcela
from app.services.parcela_service import calcular_vencimentos
from tests.integration.conftest import SENHA_PADRAO


def _criar_locacao(client, headers, cliente, cilindro, lote, data_inicio: date, dia: int, meses: int = 6):
    resposta = client.post("/locacoes", headers=headers, json={
        "cliente_id": str(cliente.id), "valor_mensal": "300.00", "dia_vencimento": dia,
        "duracao_meses": meses, "data_inicio": data_inicio.isoformat(),
        "itens": [{"cilindro_id": str(cilindro.id), "lote_id": str(lote.id)}],
    })
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def _locacao_com_atraso(client, headers, criar_cliente, criar_cilindro, criar_lote, hoje):
    """Locação que começou há ~70 dias: tem parcelas vencidas e futuras."""
    inicio = hoje - timedelta(days=70)
    dia = min(inicio.day, 28)
    locacao = _criar_locacao(client, headers, criar_cliente(), criar_cilindro(), criar_lote(), inicio, dia)
    vencimentos = calcular_vencimentos(inicio, dia, 6)
    return locacao, vencimentos


def _parcelas(client, headers, filtro):
    resposta = client.get("/parcelas", headers=headers, params={"filtro": filtro})
    assert resposta.status_code == 200
    return resposta.json()


# ---------- RF04 ----------

def test_rf04_filtro_atrasadas_com_dias_de_atraso(client, headers_operador, criar_cliente, criar_cilindro,
                                                   criar_lote, hoje):
    _, vencimentos = _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    esperadas = [v for v in vencimentos if v < hoje]
    assert esperadas  # o cenário precisa ter parcelas vencidas

    atrasadas = _parcelas(client, headers_operador, "atrasadas")
    assert [p["vencimento"] for p in atrasadas] == [v.isoformat() for v in esperadas]
    assert [p["dias_atraso"] for p in atrasadas] == [(hoje - v).days for v in esperadas]
    assert all(p["dias_atraso"] > 0 for p in atrasadas)
    assert atrasadas[0]["cliente_nome"].startswith("Maria Fictícia")


def test_rf04_filtros_a_vencer_pagas_e_todas(client, headers_operador, criar_cliente, criar_cilindro,
                                             criar_lote, hoje):
    _, vencimentos = _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    a_vencer = _parcelas(client, headers_operador, "a_vencer")
    assert len(a_vencer) == len([v for v in vencimentos if v >= hoje])
    assert {p["dias_atraso"] for p in a_vencer} == {0}
    assert _parcelas(client, headers_operador, "pagas") == []
    assert len(_parcelas(client, headers_operador, "todas")) == 6

    primeira = _parcelas(client, headers_operador, "atrasadas")[0]
    client.post(f"/parcelas/{primeira['id']}/baixa", headers=headers_operador)
    pagas = _parcelas(client, headers_operador, "pagas")
    assert [p["id"] for p in pagas] == [primeira["id"]]
    assert pagas[0]["dias_atraso"] == 0


def test_rf04_filtro_invalido_422(client, headers_operador):
    assert client.get("/parcelas", headers=headers_operador, params={"filtro": "x"}).status_code == 422


def test_resumo_do_painel(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    _, vencimentos = _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    # segunda locação com vencimento daqui a 2 dias
    futuro = hoje + timedelta(days=2)
    _criar_locacao(client, headers_operador, criar_cliente(), criar_cilindro(), criar_lote(), hoje, futuro.day, 1)

    resumo = client.get("/parcelas/resumo", headers=headers_operador).json()
    atrasadas = [v for v in vencimentos if v < hoje]
    semana = [v for v in vencimentos if hoje <= v <= hoje + timedelta(days=6)] + [futuro]
    assert resumo["parcelas_atrasadas"] == len(atrasadas)
    assert resumo["valor_atrasado"] == f"{300 * len(atrasadas)}.00"
    assert resumo["vencem_na_semana"] == len(semana)
    assert resumo["cilindros_com_clientes"] == 2


# ---------- RF05 ----------

def test_rf05_baixa_grava_data_e_usuario_e_segunda_baixa_e_recusada(client, db, headers_operador, operador,
                                                                     criar_cliente, criar_cilindro, criar_lote,
                                                                     hoje):
    _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    parcela = _parcelas(client, headers_operador, "atrasadas")[0]

    resposta = client.post(f"/parcelas/{parcela['id']}/baixa", headers=headers_operador)
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "paga"
    assert resposta.json()["data_pagamento"] == hoje.isoformat()
    gravada = db.get(Parcela, parcela["id"])
    assert gravada.baixado_por == operador.id

    segunda = client.post(f"/parcelas/{parcela['id']}/baixa", headers=headers_operador)
    assert segunda.status_code == 409
    assert "já foi paga" in segunda.json()["detail"]


def test_rf05_baixa_com_data_informada_e_data_futura_recusada(client, headers_operador, criar_cliente,
                                                              criar_cilindro, criar_lote, hoje):
    _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    p1, p2 = _parcelas(client, headers_operador, "atrasadas")[:2]
    ontem = (hoje - timedelta(days=1)).isoformat()
    ok = client.post(f"/parcelas/{p1['id']}/baixa", headers=headers_operador, json={"data_pagamento": ontem})
    assert ok.json()["data_pagamento"] == ontem
    amanha = (hoje + timedelta(days=1)).isoformat()
    futura = client.post(f"/parcelas/{p2['id']}/baixa", headers=headers_operador, json={"data_pagamento": amanha})
    assert futura.status_code == 422


def test_rf05_parcela_inexistente_404(client, headers_operador):
    resposta = client.post("/parcelas/00000000-0000-0000-0000-000000000000/baixa", headers=headers_operador)
    assert resposta.status_code == 404


def test_baixa_exige_token(client):
    assert client.post("/parcelas/00000000-0000-0000-0000-000000000000/baixa").status_code == 401
    assert client.get("/parcelas").status_code == 401


# ---------- RF06 ----------

def test_rf06_devolucao(client, db, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    locacao, vencimentos = _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro,
                                               criar_lote, hoje)
    paga = _parcelas(client, headers_operador, "atrasadas")[0]
    client.post(f"/parcelas/{paga['id']}/baixa", headers=headers_operador)

    resposta = client.post(f"/locacoes/{locacao['id']}/devolucao", headers=headers_operador,
                           json={"senha": SENHA_PADRAO})
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["status"] == "devolvida"
    assert corpo["data_fim"] == hoje.isoformat()
    assert corpo["cilindros"][0]["data_retorno"] == hoje.isoformat()

    por_vencimento = {p["vencimento"]: p for p in corpo["parcelas"]}
    for v in vencimentos:
        p = por_vencimento[v.isoformat()]
        if p["id"] == paga["id"]:
            assert p["status"] == "paga"  # paga não é alterada
        elif v > hoje:
            assert p["status"] == "cancelada"  # futuras pendentes canceladas
        else:
            assert p["status"] == "pendente"  # vencidas continuam devidas

    db.expire_all()
    cilindro_id = db.scalar(select(LocacaoCilindro.cilindro_id))
    assert db.get(Cilindro, cilindro_id).status == StatusCilindro.EM_RECARGA
    assert db.get(Parcela, paga["id"]).status == StatusParcela.PAGA


def test_rf06_exige_reconfirmar_senha(client, db, headers_operador, criar_cliente, criar_cilindro, criar_lote,
                                      hoje):
    locacao, _ = _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    errada = client.post(f"/locacoes/{locacao['id']}/devolucao", headers=headers_operador,
                         json={"senha": "senha-errada"})
    assert errada.status_code == 400
    assert "Senha incorreta" in errada.json()["detail"]
    sem_senha = client.post(f"/locacoes/{locacao['id']}/devolucao", headers=headers_operador, json={})
    assert sem_senha.status_code == 422
    detalhe = client.get(f"/locacoes/{locacao['id']}", headers=headers_operador).json()
    assert detalhe["status"] == "ativa"


def test_rf06_nao_devolve_duas_vezes_e_cancelada_nao_recebe_baixa(client, headers_operador, criar_cliente,
                                                                    criar_cilindro, criar_lote, hoje):
    locacao, _ = _locacao_com_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    url = f"/locacoes/{locacao['id']}/devolucao"
    assert client.post(url, headers=headers_operador, json={"senha": SENHA_PADRAO}).status_code == 200
    segunda = client.post(url, headers=headers_operador, json={"senha": SENHA_PADRAO})
    assert segunda.status_code == 409

    cancelada = next(p for p in _parcelas(client, headers_operador, "todas") if p["status"] == "cancelada")
    resposta = client.post(f"/parcelas/{cancelada['id']}/baixa", headers=headers_operador)
    assert resposta.status_code == 409
    assert "cancelada" in resposta.json()["detail"]


def test_rf06_locacao_inexistente_404(client, headers_operador):
    resposta = client.post("/locacoes/00000000-0000-0000-0000-000000000000/devolucao", headers=headers_operador,
                           json={"senha": SENHA_PADRAO})
    assert resposta.status_code == 404


def test_cilindro_devolvido_fica_em_recarga_e_nao_pode_ser_locado(client, headers_operador, criar_cliente,
                                                                  criar_cilindro, criar_lote, hoje):
    cilindro, lote = criar_cilindro(), criar_lote()
    locacao = _criar_locacao(client, headers_operador, criar_cliente(), cilindro, lote, hoje, 10)
    client.post(f"/locacoes/{locacao['id']}/devolucao", headers=headers_operador, json={"senha": SENHA_PADRAO})
    nova = client.post("/locacoes", headers=headers_operador, json={
        "cliente_id": str(criar_cliente().id), "valor_mensal": "300.00", "dia_vencimento": 10, "duracao_meses": 1,
        "itens": [{"cilindro_id": str(cilindro.id), "lote_id": str(lote.id)}],
    })
    assert nova.status_code == 422
    assert "em recarga" in nova.json()["detail"]
