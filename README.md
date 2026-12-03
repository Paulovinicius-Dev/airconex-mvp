# AirConeX MVP

[![CI](https://github.com/Paulovinicius-Dev/airconex-mvp/actions/workflows/ci.yml/badge.svg)](https://github.com/Paulovinicius-Dev/airconex-mvp/actions/workflows/ci.yml)

MVP acadêmico de gestão de locação de cilindros de oxigênio medicinal,
desenvolvido para a disciplina **Projeto de Software** (UDF).

> ⚠️ **Todos os dados deste repositório são fictícios.** Nomes, CPFs, telefones,
> endereços e números de série foram inventados ou gerados apenas para teste.
> Este projeto é um recorte simplificado e não contém código de nenhum sistema em produção.

## Problema

Empresas pequenas que alugam cilindros de oxigênio para uso domiciliar costumam
controlar contratos, cilindros e mensalidades em planilhas. Isso gera:

- cilindros entregues com **teste hidrostático vencido** ou com **lote de gás vencido**;
- perda de controle sobre **qual cilindro está com qual paciente**;
- **mensalidades atrasadas** que ninguém percebe a tempo.

## Público

- **Operadores** da distribuidora: cadastram clientes, registram locações e dão baixa em pagamentos.
- **Administradores**: além do que o operador faz, cadastram usuários, cilindros e lotes de gás.
- **Indiretamente, pacientes em oxigenoterapia domiciliar** e suas famílias, que dependem de
  um cilindro seguro e entregue no prazo.

## ODS 3 – Saúde e Bem-Estar

O sistema contribui para a meta 3.8 (acesso a serviços de saúde de qualidade) ao impedir,
por regra de negócio, a entrega de cilindros com teste hidrostático ou lote de gás vencidos
e ao dar rastreabilidade sobre o equipamento de cada paciente.

## Stack

| Camada | Tecnologia |
| --- | --- |
| Back-end | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 |
| Banco | PostgreSQL 16 (docker-compose localmente, service container no CI) |
| Autenticação | bcrypt (custo 12) + JWT (PyJWT, HS256, expira em 8h) |
| Front-end | React 18 + TypeScript + Vite |
| Testes | pytest, pytest-cov, httpx (TestClient) |
| CI | GitHub Actions |

## Arquitetura em camadas

```
┌──────────────────────────────────────────────┐
│ Front-end (React + TS)       frontend/src    │  telas, acessibilidade
└───────────────────────┬──────────────────────┘
                        │ HTTP/JSON + JWT (Bearer)
┌───────────────────────▼──────────────────────┐
│ Rotas (FastAPI)              app/routers/    │  autenticação, perfil, HTTP
├──────────────────────────────────────────────┤
│ Schemas (Pydantic v2)        app/schemas.py  │  validação de entrada/saída
├──────────────────────────────────────────────┤
│ Serviços (regras)            app/services/   │  RF02, RF03, RF04, RF05, RF06
├──────────────────────────────────────────────┤
│ Modelos (SQLAlchemy 2)       app/models.py   │  mapeamento ORM
├──────────────────────────────────────────────┤
│ Infra                        app/db.py,      │  conexão, config (.env),
│                              app/config.py,  │  bcrypt + JWT
│                              app/security.py │
└───────────────────────┬──────────────────────┘
                        │ SQL parametrizado
                 ┌──────▼───────┐
                 │ PostgreSQL 16│
                 └──────────────┘
```

## Como rodar localmente

Pré-requisitos: Docker, Python 3.12 e Node 20+.

```bash
# 1. Variáveis de ambiente (valores de exemplo; troque senha e JWT_SECRET)
cp .env.example .env

# 2. Banco PostgreSQL 16 (cria também o banco airconex_test)
docker compose up -d

# 3. Back-end
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements-dev.txt
cd backend
python seed.py                     # cria tabelas, usuário demo e dados fictícios
uvicorn app.main:app --reload      # http://localhost:8000/docs

# 4. Front-end (em outro terminal)
cd frontend
npm install
npm run dev                        # http://localhost:5173
```

## Usuário demo

O `backend/seed.py` cria os usuários a partir das variáveis `SEED_*` do `.env`.
Com os valores do `.env.example`:

| Perfil | E-mail | Senha |
| --- | --- | --- |
| admin | `admin@exemplo.com` | `SenhaDemo@2026` |
| operador | `operador@exemplo.com` | `OperadorDemo@2026` |

São credenciais **apenas de demonstração**; troque-as no seu `.env`.

## Como rodar os testes

Com o banco do docker-compose no ar:

```bash
cd backend
pytest --cov=app --cov-report=term-missing --cov-fail-under=80
```

- `tests/unit/`: regras puras, sem banco.
- `tests/integration/`: API completa contra o PostgreSQL (`TEST_DATABASE_URL`).

Front-end: `cd frontend && npm run lint && npm run build`.

## Integração contínua

O workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) roda em todo push e pull
request para `main`: testes do back-end com PostgreSQL 16 e cobertura mínima de 80%
(relatório publicado como artifact), além de lint e build do front-end.
