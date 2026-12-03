from datetime import UTC, datetime, timedelta

from app.models import Perfil, TentativaLogin
from tests.integration.conftest import SENHA_PADRAO

MSG_GENERICA = "E-mail ou senha inválidos"


def _login(client, email, senha=SENHA_PADRAO):
    return client.post("/auth/login", json={"email": email, "senha": senha})


def test_login_ok_devolve_token_e_dados_do_usuario(client, operador):
    resposta = _login(client, operador.email)
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["token_type"] == "bearer"
    assert corpo["access_token"]
    assert corpo["usuario"]["email"] == operador.email
    assert "senha_hash" not in corpo["usuario"]


def test_login_aceita_email_com_maiusculas(client, operador):
    assert _login(client, operador.email.upper()).status_code == 200


def test_login_senha_errada_mensagem_generica(client, operador):
    resposta = _login(client, operador.email, "senha-errada")
    assert resposta.status_code == 401
    assert resposta.json()["detail"] == MSG_GENERICA


def test_login_email_inexistente_mesma_mensagem(client):
    resposta = _login(client, "ninguem@exemplo.com", "qualquer")
    assert resposta.status_code == 401
    assert resposta.json()["detail"] == MSG_GENERICA


def test_login_usuario_inativo_recusado(client, criar_usuario):
    usuario = criar_usuario(email="inativo@exemplo.com", ativo=False)
    resposta = _login(client, usuario.email)
    assert resposta.status_code == 401
    assert resposta.json()["detail"] == MSG_GENERICA


def test_bloqueio_apos_5_tentativas_erradas(client, operador):
    for _ in range(5):
        assert _login(client, operador.email, "errada").status_code == 401
    # 6ª tentativa, mesmo com a senha correta, fica bloqueada
    resposta = _login(client, operador.email)
    assert resposta.status_code == 429
    assert "Muitas tentativas" in resposta.json()["detail"]


def test_bloqueio_e_por_email(client, operador, admin):
    for _ in range(5):
        _login(client, operador.email, "errada")
    assert _login(client, admin.email).status_code == 200


def test_tentativas_fora_da_janela_de_15_min_nao_contam(client, db, operador):
    antigo = datetime.now(UTC) - timedelta(minutes=16)
    db.add_all([TentativaLogin(email=operador.email, criado_em=antigo) for _ in range(5)])
    db.commit()
    assert _login(client, operador.email).status_code == 200


def test_login_com_sucesso_zera_contagem(client, operador):
    for _ in range(4):
        _login(client, operador.email, "errada")
    assert _login(client, operador.email).status_code == 200
    for _ in range(4):
        _login(client, operador.email, "errada")
    assert _login(client, operador.email).status_code == 200


def test_rota_protegida_sem_token_401(client):
    resposta = client.get("/auth/me")
    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_rota_protegida_com_token_invalido_401(client):
    resposta = client.get("/auth/me", headers={"Authorization": "Bearer token.invalido.aqui"})
    assert resposta.status_code == 401


def test_me_com_token_valido(client, headers_operador, operador):
    resposta = client.get("/auth/me", headers=headers_operador)
    assert resposta.status_code == 200
    assert resposta.json()["email"] == operador.email


def test_token_de_usuario_desativado_deixa_de_valer(client, db, headers_operador, operador):
    operador.ativo = False
    db.add(operador)
    db.commit()
    assert client.get("/auth/me", headers=headers_operador).status_code == 401


def test_operador_recebe_403_ao_criar_usuario(client, headers_operador):
    resposta = client.post(
        "/auth/usuarios",
        headers=headers_operador,
        json={"nome": "Novo Fictício", "email": "novo@exemplo.com", "senha": "SenhaNova@1"},
    )
    assert resposta.status_code == 403


def test_admin_cria_usuario_com_troca_obrigatoria(client, headers_admin):
    dados = {"nome": "João Fictício", "email": "Joao@Exemplo.com", "senha": "SenhaNova@1", "perfil": "operador"}
    resposta = client.post("/auth/usuarios", headers=headers_admin, json=dados)
    assert resposta.status_code == 201
    assert resposta.json()["email"] == "joao@exemplo.com"
    assert resposta.json()["troca_obrigatoria"] is True
    duplicado = client.post("/auth/usuarios", headers=headers_admin, json=dados)
    assert duplicado.status_code == 409


def test_trocar_senha(client, headers_operador, operador):
    errada = client.post("/auth/trocar-senha", headers=headers_operador,
                         json={"senha_atual": "errada", "nova_senha": "OutraSenha@9"})
    assert errada.status_code == 400
    ok = client.post("/auth/trocar-senha", headers=headers_operador,
                     json={"senha_atual": SENHA_PADRAO, "nova_senha": "OutraSenha@9"})
    assert ok.status_code == 204
    assert _login(client, operador.email, "OutraSenha@9").status_code == 200


def test_validacao_nao_ecoa_a_senha_enviada(client, headers_admin):
    resposta = client.post("/auth/usuarios", headers=headers_admin,
                           json={"nome": "X" * 200, "email": "a@exemplo.com", "senha": "curta"})
    assert resposta.status_code == 422
    assert "curta" not in resposta.text
    campos = {e["campo"] for e in resposta.json()["detail"]}
    assert {"nome", "senha"} <= campos


def test_perfil_admin_no_token(client, headers_admin):
    assert client.get("/auth/me", headers=headers_admin).json()["perfil"] == Perfil.ADMIN.value
