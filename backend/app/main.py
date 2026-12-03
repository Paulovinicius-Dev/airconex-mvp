"""Ponto de entrada da API AirConeX MVP."""

import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import models  # noqa: F401  (registra os modelos no metadata)
from app.config import get_settings
from app.db import Base, engine
from app.routers import auth, cilindros, clientes, locacoes, parcelas
from app.security import mascarar
from app.services import ErroNegocio

logger = logging.getLogger("airconex")

ERRO_INTERNO = "Erro interno. Tente novamente mais tarde."


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(
    title="AirConeX MVP",
    description="MVP acadêmico de locação de cilindros de oxigênio medicinal. Dados fictícios.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().cors_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def erro_validacao(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # Não devolve o valor enviado ("input"), que pode conter CPF ou senha.
    erros = [
        {
            "campo": ".".join(str(p) for p in e["loc"] if p != "body"),
            "mensagem": e["msg"].removeprefix("Value error, "),
        }
        for e in exc.errors()
    ]
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": erros})


@app.exception_handler(ErroNegocio)
async def erro_negocio(_request: Request, exc: ErroNegocio) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.mensagem})


@app.exception_handler(Exception)
async def erro_inesperado(request: Request, exc: Exception) -> JSONResponse:
    detalhe = "".join(traceback.format_exception(exc))
    logger.error("Erro não tratado em %s %s\n%s", request.method, request.url.path, mascarar(detalhe))
    return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"detail": ERRO_INTERNO})


@app.get("/health", tags=["infra"])
def health() -> dict[str, str]:
    """Verificação de vida (não expõe dados)."""
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(clientes.router)
app.include_router(cilindros.router)
app.include_router(cilindros.router_lotes)
app.include_router(locacoes.router)
app.include_router(parcelas.router)
