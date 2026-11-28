"""Access token JWT e refresh token opaco (REQ-17 a REQ-20, REQ-24 a REQ-28)."""
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import jwt

from app.core.config import get_settings
from app.core.crypto import keyed_hash
from app.core.errors import AppError


@lru_cache
def _keys() -> tuple[bytes, bytes]:
    s = get_settings()
    with open(s.jwt_private_key_path, "rb") as f:
        private = f.read()
    with open(s.jwt_public_key_path, "rb") as f:
        public = f.read()
    return private, public


def hash_ip(ip: str) -> str:
    return keyed_hash(ip, "jwt-ip")


def hash_ua(ua: str) -> str:
    return keyed_hash(ua, "jwt-ua")


def _invalid() -> AppError:
    return AppError("AUTH_003", "Token inválido, expirado ou revogado.", 401)


def create_access_token(user_id, session_id, ip: str, ua: str,
                        now: datetime | None = None) -> tuple[str, str, datetime]:
    s = get_settings()
    now = now or datetime.now(timezone.utc)
    exp = now + timedelta(minutes=s.access_token_minutes)  # REQ-18
    jti = uuid.uuid4().hex                                  # REQ-24
    payload = {
        "sub": str(user_id), "jti": jti, "use": "access",
        "iat": int(now.timestamp()), "exp": exp,            # REQ-25
        "session_id": str(session_id),                      # REQ-28
        "ip": hash_ip(ip),                                  # REQ-26
        "ua_hash": hash_ua(ua),                             # REQ-27
    }
    return jwt.encode(payload, _keys()[0], algorithm=s.jwt_algorithm), jti, exp


def create_challenge_token(user_id) -> str:
    """Prova curta de que a senha foi aceita. Não serve como access token (REQ-15)."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "jti": uuid.uuid4().hex, "use": "2fa",
               "iat": int(now.timestamp()), "exp": now + timedelta(minutes=5)}
    return jwt.encode(payload, _keys()[0], algorithm=s.jwt_algorithm)


def decode_token(token: str, use: str) -> dict:
    s = get_settings()
    try:
        claims = jwt.decode(token, _keys()[1], algorithms=[s.jwt_algorithm],  # nunca "none"
                            options={"require": ["exp", "iat", "jti", "sub"]})
    except jwt.PyJWTError:
        raise _invalid()
    if claims.get("use") != use:
        raise _invalid()
    return claims


def new_refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)  # 256 bits de um CSPRNG (REQ-19)
    return raw, hash_refresh(raw)


def hash_refresh(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
