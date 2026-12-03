"""O seed cria o cenário fictício de demonstração descrito no README."""

from sqlalchemy import func, select

import seed
from app.models import Cilindro, Cliente, Locacao, Parcela, Perfil, StatusCilindro, StatusParcela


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
