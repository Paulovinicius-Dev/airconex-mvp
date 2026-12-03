CILINDRO = {
    "numero_serie": "CIL-FIC-0001",
    "capacidade_m3": "1.00",
    "data_teste_hidrostatico": "2025-06-01",
    "validade_teste": "2030-06-01",
}
LOTE = {"numero_lote": "L-2026-01", "fabricante": "Gases Fictícios Ltda",
        "data_envase": "2026-11-01", "data_validade": "2028-11-01"}


def test_admin_cadastra_cilindro(client, headers_admin):
    resposta = client.post("/cilindros", headers=headers_admin, json=CILINDRO)
    assert resposta.status_code == 201
    assert resposta.json()["status"] == "disponivel"
    duplicado = client.post("/cilindros", headers=headers_admin, json=CILINDRO)
    assert duplicado.status_code == 409


def test_operador_recebe_403_em_cilindro_e_lote(client, headers_operador):
    assert client.post("/cilindros", headers=headers_operador, json=CILINDRO).status_code == 403
    assert client.post("/lotes", headers=headers_operador, json=LOTE).status_code == 403


def test_operador_pode_listar_cilindros_e_lotes(client, headers_admin, headers_operador):
    client.post("/cilindros", headers=headers_admin, json=CILINDRO)
    client.post("/lotes", headers=headers_admin, json=LOTE)
    assert len(client.get("/cilindros", headers=headers_operador).json()) == 1
    assert len(client.get("/lotes", headers=headers_operador).json()) == 1


def test_lote_unico_por_numero_e_fabricante(client, headers_admin):
    assert client.post("/lotes", headers=headers_admin, json=LOTE).status_code == 201
    assert client.post("/lotes", headers=headers_admin, json=LOTE).status_code == 409
    outro_fabricante = {**LOTE, "fabricante": "Outro Fabricante Fictício"}
    assert client.post("/lotes", headers=headers_admin, json=outro_fabricante).status_code == 201


def test_lote_validade_antes_do_envase_422(client, headers_admin):
    resposta = client.post("/lotes", headers=headers_admin, json={**LOTE, "data_validade": "2026-10-01"})
    assert resposta.status_code == 422


def test_capacidade_negativa_422(client, headers_admin):
    resposta = client.post("/cilindros", headers=headers_admin, json={**CILINDRO, "capacidade_m3": "-1"})
    assert resposta.status_code == 422
