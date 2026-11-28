"""Autenticação de cada requisição (REQ-22, REQ-25 a REQ-28). Ver a Figura 4 da especificação."""
import hmac
import uuid
from dataclasses import dataclass
from datetime import timezone

from fastapi import Depends, Request
from sqlalchemy.orm import Session as DbSession

from app.api.v1.common import meta
from app.core import tokens
from app.core.errors import AppError
from app.db.models import Session, TokenDenylist, User
from app.db.session import get_db
from app.services import audit


@dataclass
class AuthContext:
    user: User
    claims: dict
    session: Session
    ip: str
    ua: str


def _unauth() -> AppError:
    return AppError("AUTH_003", "Não autenticado ou sessão encerrada.", 401)


def get_auth(request: Request, db: DbSession = Depends(get_db)) -> AuthContext:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _unauth()
    claims = tokens.decode_token(token, "access")           # assinatura e validade
    if db.get(TokenDenylist, claims["jti"]):                # REQ-22
        raise _unauth()
    try:
        sess = db.get(Session, uuid.UUID(claims["session_id"]))
        user = db.get(User, uuid.UUID(claims["sub"]))
    except (KeyError, ValueError):
        raise _unauth()
    if sess is None or user is None or sess.revoked_at is not None:  # REQ-28
        raise _unauth()
    changed = user.password_changed_at
    changed = changed if changed.tzinfo else changed.replace(tzinfo=timezone.utc)
    if claims["iat"] < int(changed.timestamp()):                     # REQ-25
        raise _unauth()

    ip, ua = meta(request)
    if not hmac.compare_digest(claims.get("ua_hash", ""), tokens.hash_ua(ua)):  # REQ-27
        raise _unauth()
    if not hmac.compare_digest(claims.get("ip", ""), tokens.hash_ip(ip)):       # REQ-26: só alerta
        audit.record(db, "ip_mismatch", "alert", ip, ua, user.id)
        db.commit()
    return AuthContext(user, claims, sess, ip, ua)
