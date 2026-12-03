from tests.fabricas import cliente_payload


def test_rf01_cadastra_cliente(client, headers_operador):
    resposta = client.post("/clientes", headers=headers_operador, json=cliente_payload(cpf="529.982.247-25"))
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["cpf"] == "52998224725"
    assert corpo["ativo"] is True


def test_rf01_cpf_duplicado_409(client, headers_operador):
    client.post("/clientes", headers=headers_operador, json=cliente_payload(1, cpf="529.982.247-25"))
    resposta = client.post("/clientes", headers=headers_operador, json=cliente_payload(2, cpf="52998224725"))
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == "Cliente já cadastrado"


def test_rf01_cpf_invalido_422_sem_ecoar_o_valor(client, headers_operador):
    resposta = client.post("/clientes", headers=headers_operador, json=cliente_payload(cpf="529.982.247-24"))
    assert resposta.status_code == 422
    assert resposta.json()["detail"] == [{"campo": "cpf", "mensagem": "CPF inválido"}]
    assert "529.982.247-24" not in resposta.text


def test_clientes_exige_token(client):
    assert client.get("/clientes").status_code == 401
    assert client.post("/clientes", json=cliente_payload()).status_code == 401


def test_busca_por_nome_e_por_cpf(client, headers_operador):
    for i in range(3):
        client.post("/clientes", headers=headers_operador, json=cliente_payload(i))
    alvo = cliente_payload(9, nome="Joana Exemplo")
    client.post("/clientes", headers=headers_operador, json=alvo)

    por_nome = client.get("/clientes", headers=headers_operador, params={"busca": "joana"}).json()
    assert [c["nome"] for c in por_nome] == ["Joana Exemplo"]

    por_cpf = client.get("/clientes", headers=headers_operador, params={"busca": alvo["cpf"][:6]}).json()
    assert alvo["cpf"] in [c["cpf"] for c in por_cpf]

    todos = client.get("/clientes", headers=headers_operador).json()
    assert len(todos) == 4


def test_sql_injection_na_busca_nao_retorna_registros_extras(client, headers_operador):
    for i in range(3):
        client.post("/clientes", headers=headers_operador, json=cliente_payload(i))
    for ataque in ["' OR '1'='1", "%' OR 1=1 --", "%", "_", "'; DROP TABLE cliente; --"]:
        resposta = client.get("/clientes", headers=headers_operador, params={"busca": ataque})
        assert resposta.status_code == 200
        assert resposta.json() == [], ataque
    # a tabela continua intacta
    assert len(client.get("/clientes", headers=headers_operador).json()) == 3


def test_xss_salvo_no_endereco_volta_como_texto(client, headers_operador):
    payload = "<script>alert('xss')</script> Rua Fictícia"
    criado = client.post("/clientes", headers=headers_operador, json=cliente_payload(endereco_entrega=payload))
    assert criado.status_code == 201
    resposta = client.get(f"/clientes/{criado.json()['id']}", headers=headers_operador)
    assert resposta.headers["content-type"].startswith("application/json")
    assert resposta.json()["endereco_entrega"] == payload


def test_cliente_inexistente_404(client, headers_operador):
    resposta = client.get("/clientes/00000000-0000-0000-0000-000000000000", headers=headers_operador)
    assert resposta.status_code == 404
