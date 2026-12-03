import logging

from app.main import app


def _rota_que_quebra():
    raise RuntimeError("falha com CPF 529.982.247-25 e Bearer eyJa.eyJb.c1")


app.add_api_route("/_teste/erro", _rota_que_quebra, include_in_schema=False)


def test_handler_global_mensagem_generica_e_log_sem_cpf_ou_token(client, caplog):
    with caplog.at_level(logging.ERROR, logger="airconex"):
        resposta = client.get("/_teste/erro")
    assert resposta.status_code == 500
    assert resposta.json() == {"detail": "Erro interno. Tente novamente mais tarde."}
    assert "529.982.247-25" not in resposta.text
    log = caplog.text
    assert "RuntimeError" in log
    assert "529.982.247-25" not in log
    assert "eyJa.eyJb.c1" not in log


def test_cors_permite_somente_a_origem_configurada(client):
    pre = {"Access-Control-Request-Method": "GET"}
    ok = client.options("/health", headers={"Origin": "http://localhost:5173", **pre})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    negado = client.options("/health", headers={"Origin": "http://site-malicioso.exemplo", **pre})
    assert "access-control-allow-origin" not in negado.headers
