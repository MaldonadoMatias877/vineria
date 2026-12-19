import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# En desarrollo se lee backend/.env; en producción lo inyecta systemd.
load_dotenv(Path(__file__).parent / ".env")

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
ES_PRODUCCION = APP_ENV in {"prod", "production"}
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    if ES_PRODUCCION:
        raise RuntimeError("DATABASE_URL es obligatoria cuando APP_ENV=production")
    DATABASE_URL = (
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/inventario_vineria"
    )


def _env_int(nombre: str, predeterminado: int) -> int:
    valor = os.getenv(nombre)
    if valor is None or valor.strip() == "":
        return predeterminado
    try:
        return int(valor)
    except ValueError:
        return predeterminado


# Dimensionar para que workers * (pool_size + max_overflow) < max_connections de PostgreSQL.
DB_POOL_SIZE = _env_int("DB_POOL_SIZE", 5)
DB_MAX_OVERFLOW = _env_int("DB_MAX_OVERFLOW", 10)
DB_POOL_TIMEOUT = _env_int("DB_POOL_TIMEOUT", 30)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=DB_POOL_SIZE,
    max_overflow=DB_MAX_OVERFLOW,
    pool_timeout=DB_POOL_TIMEOUT,
)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
