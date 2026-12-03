"""Cria as tabelas e os usuários demo a partir das variáveis de ambiente (SEED_*).

Uso:  python seed.py
Todos os dados criados são FICTÍCIOS. Rodar de novo não duplica registros.
"""

from pydantic_settings import BaseSettings
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import Base, SessionLocal, engine
from app.models import Perfil, Usuario
from app.security import hash_senha


class SeedSettings(BaseSettings):
    model_config = Settings.model_config  # mesmo arquivo .env da aplicação

    seed_admin_nome: str = "Ana Demonstração"
    seed_admin_email: str
    seed_admin_senha: str
    seed_operador_email: str
    seed_operador_senha: str


def garantir_usuario(db: Session, nome: str, email: str, senha: str, perfil: Perfil) -> Usuario:
    email = email.lower()
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario is None:
        usuario = Usuario(nome=nome, email=email, senha_hash=hash_senha(senha), perfil=perfil)
        db.add(usuario)
        db.flush()
        print(f"Usuário criado: {email} ({perfil.value})")
    return usuario


def popular(db: Session, cfg: SeedSettings) -> None:
    garantir_usuario(db, cfg.seed_admin_nome, cfg.seed_admin_email, cfg.seed_admin_senha, Perfil.ADMIN)
    garantir_usuario(db, "Otávio Operador Fictício", cfg.seed_operador_email, cfg.seed_operador_senha,
                     Perfil.OPERADOR)


def main() -> None:
    cfg = SeedSettings()
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        popular(db, cfg)
        db.commit()
    print("Seed concluído (dados fictícios).")


if __name__ == "__main__":
    main()
