"""O seed cria o cenário fictício de demonstração descrito no README."""

from sqlalchemy import func, select

import seed
from app.models import Cilindro, Cliente, Locacao, Parcela, Perfil, StatusCilindro, StatusParcela, TentativaLogin
from app.security import verificar_senha


def _parcelas_de(db, nome):
    consulta = select(Parcela).join(Locacao).join(Cliente).where(Cliente.nome == nome)
    return list(db.scalars(consulta))


def test_seed_cria_cenario_de_demonstracao(db, criar_usuario, hoje):
    admin = criar_usuario(email="admin.seed@exemplo.com", perfil=Perfil.ADMIN)
    seed.popular_dominio(db, admin, hoje)

    nomes = set(db.scalars(select(Cliente.nome)))
    assert nomes == {"Maria Fictícia", "João Exemplo", "Carlos Modelo", "Lúcia Demonstração"}

    mes_anterior = seed._primeiro_dia_do_mes_anterior(hoje)
    for nome in ("Carlos Modelo", "Lúcia Demonstração"):
        atrasadas = [p for p in _parcelas_de(db, nome) if p.status == StatusParcela.PENDENTE and p.vencimento < hoje]
        assert [p.competencia for p in atrasadas] == [mes_anterior], nome

    pagas = db.scalar(select(func.count()).select_from(Parcela).where(Parcela.status == StatusParcela.PAGA))
    assert pagas >= 1

    def contar(*condicoes):
        return db.scalar(select(func.count()).select_from(Cilindro).where(*condicoes))

    assert contar(Cilindro.status == StatusCilindro.DISPONIVEL, Cilindro.validade_teste >= hoje) == 2
    assert contar(Cilindro.validade_teste < hoje) == 1

    # rodar de novo não duplica
    seed.popular_dominio(db, admin, hoje)
    assert db.scalar(select(func.count()).select_from(Cliente)) == 4


def test_senhas_demo_nao_tem_valor_padrao_no_codigo():
    campos = seed.SeedSettings.model_fields
    assert campos["seed_admin_senha"].is_required()
    assert campos["seed_operador_senha"].is_required()


def test_seed_sincroniza_senha_do_usuario_demo_e_libera_bloqueio(db, client):
    seed.garantir_usuario(db, "Ana", "demo@exemplo.com", "SenhaAntiga@1", Perfil.ADMIN)
    db.add_all([TentativaLogin(email="demo@exemplo.com") for _ in range(5)])
    db.commit()
    assert client.post("/auth/login", json={"email": "demo@exemplo.com", "senha": "SenhaNova@2"}).status_code == 429

    usuario = seed.garantir_usuario(db, "Ana", "demo@exemplo.com", "SenhaNova@2", Perfil.ADMIN)
    db.commit()
    assert verificar_senha("SenhaNova@2", usuario.senha_hash)
    assert client.post("/auth/login", json={"email": "demo@exemplo.com", "senha": "SenhaNova@2"}).status_code == 200


def test_seed_nao_mexe_no_usuario_se_a_senha_ja_confere(db):
    criado = seed.garantir_usuario(db, "Ana", "demo2@exemplo.com", "Mesma@123", Perfil.ADMIN)
    db.commit()
    hash_original = criado.senha_hash
    seed.garantir_usuario(db, "Ana", "demo2@exemplo.com", "Mesma@123", Perfil.ADMIN)
    assert criado.senha_hash == hash_original


def test_seed_altera_somente_os_usuarios_de_seed_admin_e_seed_operador(db, criar_usuario):
    outro = criar_usuario(email="outra.pessoa@exemplo.com", perfil=Perfil.OPERADOR)
    hash_outro = outro.senha_hash
    db.add_all([TentativaLogin(email="outra.pessoa@exemplo.com") for _ in range(5)])
    db.commit()
    cfg = seed.SeedSettings(seed_admin_email="admin.demo@exemplo.com", seed_admin_senha="Admin@Demo1",
                            seed_operador_email="op.demo@exemplo.com", seed_operador_senha="Op@Demo123")
    seed.popular(db, cfg)
    db.commit()
    db.refresh(outro)
    assert outro.senha_hash == hash_outro
    restantes = db.scalar(select(func.count()).select_from(TentativaLogin)
                          .where(TentativaLogin.email == "outra.pessoa@exemplo.com"))
    assert restantes == 5


def test_diagnostico_do_seed_nao_imprime_senha_nem_hash(db, capsys):
    usuario = seed.garantir_usuario(db, "Ana", "diag@exemplo.com", "SegredoDiag@9", Perfil.ADMIN)
    seed.garantir_usuario(db, "Ana", "diag@exemplo.com", "OutroSegredo@8", Perfil.ADMIN)
    saida = capsys.readouterr().out
    assert "existia=não" in saida and "usuário criado" in saida
    assert "senha do ambiente conferia=não" in saida and "sincronizada" in saida
    for proibido in ("SegredoDiag@9", "OutroSegredo@8", usuario.senha_hash):
        assert proibido not in saida
