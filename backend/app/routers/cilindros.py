"""Cadastro (admin) e consulta de cilindros e lotes de gás."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Cilindro, LoteGas
from app.schemas import CilindroEntrada, CilindroSaida, LoteEntrada, LoteSaida
from app.security import DB, AdminAtual, UsuarioAtual
from app.services.locacao_service import motivo_bloqueio_cilindro
from app.services.parcela_service import hoje_sp

router = APIRouter(prefix="/cilindros", tags=["cilindros"])
router_lotes = APIRouter(prefix="/lotes", tags=["lotes de gás"])


@router.post("", response_model=CilindroSaida, status_code=status.HTTP_201_CREATED)
def criar_cilindro(dados: CilindroEntrada, _admin: AdminAtual, db: DB) -> Cilindro:
    cilindro = Cilindro(**dados.model_dump())
    db.add(cilindro)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Número de série já cadastrado") from None
    db.refresh(cilindro)
    return cilindro


@router.get("", response_model=list[CilindroSaida])
def listar_cilindros(_usuario: UsuarioAtual, db: DB) -> list[CilindroSaida]:
    hoje = hoje_sp()
    saida = []
    for cilindro in db.scalars(select(Cilindro).order_by(Cilindro.numero_serie)):
        motivo = motivo_bloqueio_cilindro(cilindro, hoje)
        item = CilindroSaida.model_validate(cilindro)
        saida.append(item.model_copy(update={"disponivel": motivo is None, "motivo_indisponivel": motivo}))
    return saida


@router_lotes.post("", response_model=LoteSaida, status_code=status.HTTP_201_CREATED)
def criar_lote(dados: LoteEntrada, _admin: AdminAtual, db: DB) -> LoteGas:
    lote = LoteGas(**dados.model_dump())
    db.add(lote)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Lote já cadastrado para este fabricante") from None
    db.refresh(lote)
    return lote


@router_lotes.get("", response_model=list[LoteSaida])
def listar_lotes(_usuario: UsuarioAtual, db: DB) -> list[LoteGas]:
    return list(db.scalars(select(LoteGas).order_by(LoteGas.data_validade.desc())))
