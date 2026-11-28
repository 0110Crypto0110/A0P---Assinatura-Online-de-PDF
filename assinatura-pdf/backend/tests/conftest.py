import os
import tempfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

_d = tempfile.mkdtemp()
_key = ec.generate_private_key(ec.SECP256R1())
with open(f"{_d}/priv.pem", "wb") as f:
    f.write(_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                               serialization.NoEncryption()))
with open(f"{_d}/pub.pem", "wb") as f:
    f.write(_key.public_key().public_bytes(serialization.Encoding.PEM,
                                           serialization.PublicFormat.SubjectPublicKeyInfo))

os.environ.update(
    ENVIRONMENT="development",
    DATABASE_URL="postgresql+psycopg://u:p@localhost/db",
    JWT_ALGORITHM="ES256",
    JWT_PRIVATE_KEY_PATH=f"{_d}/priv.pem",
    JWT_PUBLIC_KEY_PATH=f"{_d}/pub.pem",
    MASTER_KEY="x" * 40,
    CORS_ORIGINS="http://localhost:5173",
    RP_ID="localhost",
    RP_NAME="Teste",
    COOKIE_SECURE="true",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.rate_limit import reset_all  # noqa: E402
from app.db import models  # noqa: E402,F401
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with Session() as db:
            yield db

    app = create_app()
    app.dependency_overrides[get_db] = override
    reset_all()
    # https: o cookie do refresh token é Secure
    return TestClient(app, base_url="https://testserver")
