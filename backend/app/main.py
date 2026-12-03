"""Ponto de entrada da API AirConeX MVP."""

from fastapi import FastAPI

app = FastAPI(
    title="AirConeX MVP",
    description="MVP acadêmico de locação de cilindros de oxigênio medicinal. Dados fictícios.",
    version="0.1.0",
)


@app.get("/health", tags=["infra"])
def health() -> dict[str, str]:
    """Verificação de vida (não expõe dados)."""
    return {"status": "ok"}
