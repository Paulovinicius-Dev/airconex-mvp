from datetime import date, timedelta

from sqlalchemy import func, select

from app.models import Cilindro, Locacao, LocacaoCilindro, Parcela, StatusCilindro


def _payload(cliente, itens, **extra):
    dados = {
        "cliente_id": str(cliente.id),
        "valor_mensal": "250.00",
        "dia_vencimento": 10,
        "duracao_meses": 6,
        "data_inicio": "2026-03-05",
        "itens": [{"cilindro_id": str(c.id), "lote_id": str(lote.id)} for c, lote in itens],
    }
    dados.update(extra)
    return dados


def _contar(db, modelo):
    return db.scalar(select(func.count()).select_from(modelo))


def test_rf02_gera_6_parcelas_no_dia_10(client, db, headers_operador, operador, criar_cliente,
                                        criar_cilindro, criar_lote, hoje):
    cliente, cilindro, lote = criar_cliente(), criar_cilindro(), criar_lote()
    resposta = client.post("/locacoes", headers=headers_operador, json=_payload(cliente, [(cilindro, lote)]))

    assert resposta.status_code == 201, resposta.text
    corpo = resposta.json()
    assert corpo["status"] == "ativa"
    assert corpo["cliente_nome"] == cliente.nome
    parcelas = corpo["parcelas"]
    assert len(parcelas) == 6
    assert [p["vencimento"] for p in parcelas] == [f"2026-{m:02d}-10" for m in range(3, 9)]
    assert {p["status"] for p in parcelas} == {"pendente"}
    assert {p["valor"] for p in parcelas} == {"250.00"}
    assert [p["competencia"] for p in parcelas] == [f"2026-{m:02d}-01" for m in range(3, 9)]

    db.expire_all()
    assert db.get(Cilindro, cilindro.id).status == StatusCilindro.COM_CLIENTE
    item = db.scalar(select(LocacaoCilindro))
    assert item.lote_id == lote.id
    assert item.data_saida == hoje
    assert item.data_retorno is None
    assert db.scalar(select(Locacao)).criado_por == operador.id


def test_rf03_cilindro_com_teste_vencido_422_e_nada_gravado(client, db, headers_operador, criar_cliente,
                                                             criar_cilindro, criar_lote, hoje):
    cliente = criar_cliente()
    vencido = criar_cilindro(validade_teste=hoje - timedelta(days=1))
    resposta = client.post("/locacoes", headers=headers_operador,
                           json=_payload(cliente, [(vencido, criar_lote())]))

    assert resposta.status_code == 422
    assert "teste hidrostático vencido" in resposta.json()["detail"]
    assert _contar(db, Locacao) == 0
    assert _contar(db, Parcela) == 0
    assert _contar(db, LocacaoCilindro) == 0
    db.expire_all()
    assert db.get(Cilindro, vencido.id).status == StatusCilindro.DISPONIVEL


def test_rf03_lote_vencido_422(client, db, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    resposta = client.post(
        "/locacoes", headers=headers_operador,
        json=_payload(criar_cliente(), [(criar_cilindro(), criar_lote(data_validade=hoje - timedelta(days=1)))]),
    )
    assert resposta.status_code == 422
    assert "lote de gás" in resposta.json()["detail"]
    assert "vencido" in resposta.json()["detail"]
    assert _contar(db, Locacao) == 0


def test_rf03_cilindro_ja_com_cliente_422(client, headers_operador, criar_cliente, criar_cilindro, criar_lote):
    cilindro, lote = criar_cilindro(), criar_lote()
    primeira = client.post("/locacoes", headers=headers_operador, json=_payload(criar_cliente(), [(cilindro, lote)]))
    assert primeira.status_code == 201
    segunda = client.post("/locacoes", headers=headers_operador, json=_payload(criar_cliente(), [(cilindro, lote)]))
    assert segunda.status_code == 422
    assert segunda.json()["detail"] == f"O cilindro {cilindro.numero_serie} já está com um cliente."


def test_rf03_um_cilindro_invalido_cancela_a_locacao_inteira(client, db, headers_operador, criar_cliente,
                                                              criar_cilindro, criar_lote):
    bom = criar_cilindro()
    em_manutencao = criar_cilindro(status=StatusCilindro.MANUTENCAO)
    lote = criar_lote()
    resposta = client.post("/locacoes", headers=headers_operador,
                           json=_payload(criar_cliente(), [(bom, lote), (em_manutencao, lote)]))
    assert resposta.status_code == 422
    assert "em manutenção" in resposta.json()["detail"]
    db.expire_all()
    assert db.get(Cilindro, bom.id).status == StatusCilindro.DISPONIVEL
    assert _contar(db, Locacao) == 0


def test_locacao_com_dois_cilindros(client, headers_operador, criar_cliente, criar_cilindro, criar_lote):
    lote = criar_lote()
    resposta = client.post("/locacoes", headers=headers_operador,
                           json=_payload(criar_cliente(), [(criar_cilindro(), lote), (criar_cilindro(), lote)]))
    assert resposta.status_code == 201
    assert len(resposta.json()["cilindros"]) == 2


def test_cilindro_repetido_422(client, headers_operador, criar_cliente, criar_cilindro, criar_lote):
    cilindro, lote = criar_cilindro(), criar_lote()
    resposta = client.post("/locacoes", headers=headers_operador,
                           json=_payload(criar_cliente(), [(cilindro, lote), (cilindro, lote)]))
    assert resposta.status_code == 422


def test_cliente_cilindro_ou_lote_inexistente_404(client, headers_operador, criar_cliente, criar_cilindro,
                                                  criar_lote, db):
    cliente, cilindro, lote = criar_cliente(), criar_cilindro(), criar_lote()
    nulo = "00000000-0000-0000-0000-000000000000"

    base = _payload(cliente, [(cilindro, lote)])
    sem_cliente = {**base, "cliente_id": nulo}
    sem_cilindro = {**base, "itens": [{"cilindro_id": nulo, "lote_id": str(lote.id)}]}
    sem_lote = {**base, "itens": [{"cilindro_id": str(cilindro.id), "lote_id": nulo}]}
    for dados, mensagem in [(sem_cliente, "Cliente"), (sem_cilindro, "Cilindro"), (sem_lote, "Lote")]:
        resposta = client.post("/locacoes", headers=headers_operador, json=dados)
        assert resposta.status_code == 404
        assert mensagem in resposta.json()["detail"]
    assert _contar(db, Locacao) == 0


def test_validacoes_de_entrada(client, headers_operador, criar_cliente, criar_cilindro, criar_lote):
    base = _payload(criar_cliente(), [(criar_cilindro(), criar_lote())])
    for campo, valor in [("dia_vencimento", 32), ("dia_vencimento", 0), ("valor_mensal", "0"),
                         ("duracao_meses", 0), ("itens", [])]:
        resposta = client.post("/locacoes", headers=headers_operador, json={**base, campo: valor})
        assert resposta.status_code == 422, campo


def test_data_inicio_padrao_e_hoje(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    dados = _payload(criar_cliente(), [(criar_cilindro(), criar_lote())])
    del dados["data_inicio"]
    resposta = client.post("/locacoes", headers=headers_operador, json=dados)
    assert resposta.json()["data_inicio"] == hoje.isoformat()


def test_listar_e_obter_locacao(client, headers_operador, criar_cliente, criar_cilindro, criar_lote):
    criada = client.post("/locacoes", headers=headers_operador,
                         json=_payload(criar_cliente(), [(criar_cilindro(), criar_lote())])).json()
    lista = client.get("/locacoes", headers=headers_operador, params={"status": "ativa"}).json()
    assert [loc["id"] for loc in lista] == [criada["id"]]
    assert client.get("/locacoes", headers=headers_operador, params={"status": "devolvida"}).json() == []
    detalhe = client.get(f"/locacoes/{criada['id']}", headers=headers_operador)
    assert detalhe.json()["cilindros"][0]["numero_serie"].startswith("CIL-FIC-")
    nulo = client.get("/locacoes/00000000-0000-0000-0000-000000000000", headers=headers_operador)
    assert nulo.status_code == 404


def test_previa_das_parcelas(client, headers_operador):
    resposta = client.get("/locacoes/previa", headers=headers_operador,
                          params={"dia_vencimento": 31, "duracao_meses": 3, "valor_mensal": "199.90",
                                  "data_inicio": "2026-01-31"})
    assert resposta.status_code == 200
    assert [p["vencimento"] for p in resposta.json()] == ["2026-01-31", "2026-02-28", "2026-03-31"]
    assert resposta.json()[0] == {"numero": 1, "competencia": "2026-01-01", "vencimento": "2026-01-31",
                                  "valor": "199.90"}


def test_listagem_de_cilindros_indica_indisponiveis(client, headers_operador, criar_cilindro, hoje):
    criar_cilindro()
    criar_cilindro(validade_teste=hoje - timedelta(days=1))
    cilindros = client.get("/cilindros", headers=headers_operador).json()
    assert [c["disponivel"] for c in cilindros] == [True, False]
    assert "vencido" in cilindros[1]["motivo_indisponivel"]
    assert cilindros[0]["motivo_indisponivel"] is None


def test_locacao_exige_token(client):
    assert client.post("/locacoes", json={}).status_code == 401
    assert client.get("/locacoes/previa").status_code == 401


def test_data_saida_e_hoje(db, client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    client.post("/locacoes", headers=headers_operador,
                json=_payload(criar_cliente(), [(criar_cilindro(), criar_lote())], data_inicio=str(date(2027, 1, 1))))
    assert db.scalar(select(LocacaoCilindro.data_saida)) == hoje
