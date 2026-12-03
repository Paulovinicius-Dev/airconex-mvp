# Imagem da API para produção (Railway). Build a partir da raiz do repositório.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/app ./app
COPY backend/seed.py .

RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

# A cada inicialização: roda o seed (idempotente; cria o esquema, os dados fictícios e
# alinha os usuários demo com as variáveis SEED_*) e só então sobe a API.
# O Railway define $PORT; localmente usa 8000.
CMD ["sh", "-c", "python seed.py && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
