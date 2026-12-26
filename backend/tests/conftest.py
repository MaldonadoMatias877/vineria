import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Configuración estable para las pruebas antes de importar la aplicación.
os.environ.update(
    {
        "APP_ENV": "development",
        "AUTO_ADMIN_PRIMER_USUARIO": "false",
        "WHATSAPP_NUMERO": "5491123456789",
        "PEDIDO_EXPIRA_HORAS": "24",
        "RATE_LIMIT_INGRESO": "1000/minute",
        "RATE_LIMIT_REGISTRO": "1000/minute",
        "RATE_LIMIT_ADMIN": "1000/minute",
        "RATE_LIMIT_PEDIDO": "1000/minute",
    }
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import main
from database import get_db
from db_models import Base, ProductoDB, UsuarioDB

CABECERA_MISMO_ORIGEN = {"Sec-Fetch-Site": "same-origin"}


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    Session = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    with Session() as session:
        yield session


@pytest.fixture()
def client(db_engine):
    Session = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    def override_get_db():
        with Session() as session:
            yield session

    main.app.dependency_overrides[get_db] = override_get_db
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()


@pytest.fixture()
def admin(db_session):
    usuario = UsuarioDB(
        nombre="Admin",
        email="admin@vinedia.com",
        telefono="+5491123456789",
        password_hash=main._crear_hash("Admin123"),
        es_admin=True,
    )
    db_session.add(usuario)
    db_session.commit()
    return usuario


@pytest.fixture()
def usuario_normal(db_session):
    usuario = UsuarioDB(
        nombre="Cliente",
        email="cliente@vinedia.com",
        telefono="+5491133334444",
        password_hash=main._crear_hash("Cliente123"),
        es_admin=False,
    )
    db_session.add(usuario)
    db_session.commit()
    return usuario


@pytest.fixture()
def producto(db_session):
    item = ProductoDB(
        title="Malbec",
        price=1000,
        description="Vino tinto",
        category="Vinos",
        image="/imagenes/malbec.webp",
        en_oferta=False,
        precio_oferta=None,
        stock=5,
        activo=True,
    )
    db_session.add(item)
    db_session.commit()
    return item


def iniciar_sesion(client: TestClient, email: str, password: str) -> None:
    respuesta = client.post(
        "/api/ingresar",
        json={"email": email, "password": password},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 200, respuesta.text
