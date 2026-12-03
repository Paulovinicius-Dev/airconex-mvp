"""Rodada 1 da validação: busca por cliente junto com as abas e ordenação por atraso."""

from datetime import timedelta


def _locacao(client, headers, cliente, cilindro, lote, inicio, dia):
    resposta = client.post("/locacoes", headers=headers, json={
        "cliente_id": str(cliente.id), "valor_mensal": "100.00", "dia_vencimento": dia, "duracao_meses": 6,
        "data_inicio": inicio.isoformat(),
        "itens": [{"cilindro_id": str(cilindro.id), "lote_id": str(lote.id)}],
    })
    assert resposta.status_code == 201, resposta.text


def _cenario(client, headers, criar_cliente, criar_cilindro, criar_lote, hoje):
    """Carlos com atraso maior (começou há 100 dias), Lúcia com atraso menor (há 40 dias)."""
    lote = criar_lote()
    carlos, lucia = criar_cliente("Carlos Modelo"), criar_cliente("Lúcia Demonstração")
    inicio_carlos, inicio_lucia = hoje - timedelta(days=100), hoje - timedelta(days=40)
    _locacao(client, headers, carlos, criar_cilindro(), lote, inicio_carlos, min(inicio_carlos.day, 28))
    _locacao(client, headers, lucia, criar_cilindro(), lote, inicio_lucia, min(inicio_lucia.day, 28))
    return carlos, lucia


def _listar(client, headers, **params):
    resposta = client.get("/parcelas", headers=headers, params=params)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def test_busca_combinada_com_aba_atrasadas(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    carlos, _ = _cenario(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    resultado = _listar(client, headers_operador, filtro="atrasadas", busca="carlos")
    assert resultado
    assert {p["cliente_nome"] for p in resultado} == {carlos.nome}
    assert all(p["dias_atraso"] > 0 for p in resultado)


def test_busca_em_todas_as_abas_e_sem_resultado(client, headers_operador, criar_cliente, criar_cilindro,
                                                 criar_lote, hoje):
    _, lucia = _cenario(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    assert {p["cliente_nome"] for p in _listar(client, headers_operador, busca="LÚCIA")} == {lucia.nome}
    assert len(_listar(client, headers_operador, filtro="a_vencer", busca="Lúcia")) > 0
    assert _listar(client, headers_operador, busca="Ninguém Existe") == []


def test_busca_nao_aceita_curingas_nem_sql(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    _cenario(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    for ataque in ["%", "_", "' OR '1'='1"]:
        assert _listar(client, headers_operador, busca=ataque) == [], ataque


def test_ordenacao_por_maior_atraso(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje):
    _cenario(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    atrasadas = _listar(client, headers_operador, filtro="atrasadas", ordem="atraso")
    dias = [p["dias_atraso"] for p in atrasadas]
    assert len(dias) >= 3
    assert dias == sorted(dias, reverse=True)
    assert atrasadas[0]["cliente_nome"].startswith("Carlos Modelo")


def test_ordenacao_por_atraso_na_aba_todas_coloca_atrasadas_primeiro(client, headers_operador, criar_cliente,
                                                                     criar_cilindro, criar_lote, hoje):
    _cenario(client, headers_operador, criar_cliente, criar_cilindro, criar_lote, hoje)
    todas = _listar(client, headers_operador, ordem="atraso")
    dias = [p["dias_atraso"] for p in todas]
    qtd_atrasadas = sum(1 for d in dias if d > 0)
    assert dias[:qtd_atrasadas] == sorted(dias[:qtd_atrasadas], reverse=True)
    assert all(d == 0 for d in dias[qtd_atrasadas:])


def test_ordem_invalida_422(client, headers_operador):
    assert client.get("/parcelas", headers=headers_operador, params={"ordem": "x"}).status_code == 422
