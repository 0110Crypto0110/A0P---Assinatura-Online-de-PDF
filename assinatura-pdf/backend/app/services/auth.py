"""Cadastro e autenticação por senha (REQ-02, REQ-03, REQ-04)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.core.errors import AppError
from app.core.passwords import hash_password, verify_password
from app.db.models import User
from app.services import audit, keys

MAX_ATTEMPTS = 5      # REQ-03
LOCK_MINUTES = 15

# Hash descartável: gasta o mesmo tempo quando o usuário não existe ou está
# bloqueado, para o tempo de resposta não revelar o estado da conta.
_DUMMY_HASH = hash_password("Dummy-Password-0000!")


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _invalid() -> AppError:
    # REQ-04: a mesma resposta para usuário inexistente, senha errada e conta bloqueada.
    return AppError("AUTH_001", "Credenciais inválidas.", 401)


def register(db: DbSession, name: str, email: str, password: str) -> User:
    private_key_enc, certificate_pem = keys.generate_user_credentials(name, email)  # REQ-45
    user = User(name=name, email=email, password_hash=hash_password(password),
                private_key_enc=private_key_enc, certificate_pem=certificate_pem)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError("AUTH_002", "Não foi possível concluir o cadastro.", 409)
    return user


def authenticate(db: DbSession, email: str, password: str, ip: str, ua: str) -> User:
    now = datetime.now(timezone.utc)
    user = db.scalar(select(User).where(User.email == email))

    if user is None:
        verify_password(_DUMMY_HASH, password)
        audit.record(db, "login", "failure", ip, ua)
        db.commit()
        raise _invalid()

    if user.locked_until and _aware(user.locked_until) > now:
        verify_password(_DUMMY_HASH, password)
        audit.record(db, "login", "failure", ip, ua, user.id)
        db.commit()
        raise _invalid()

    if not verify_password(user.password_hash, password):
        user.failed_attempts += 1
        if user.failed_attempts >= MAX_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            user.failed_attempts = 0
        audit.record(db, "login", "failure", ip, ua, user.id)
        db.commit()
        raise _invalid()

    user.failed_attempts = 0
    user.locked_until = None
    audit.record(db, "login", "success", ip, ua, user.id)
    db.commit()
    return user
