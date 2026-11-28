"""Sessões, refresh token com rotação e logout (REQ-19 a REQ-23, REQ-28 a REQ-30, REQ-57)."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session as DbSession

from app.core import tokens
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import RefreshToken, Session, TokenDenylist, User
from app.services import audit


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _invalid_refresh() -> AppError:
    return AppError("AUTH_004", "Sessão expirada. Entre novamente.", 401)


def issue_session(db: DbSession, user: User, ip: str, ua: str) -> tuple[str, str]:
    """Cria a sessão e devolve (access token, refresh token em claro)."""
    s = get_settings()
    now = _now()

    # REQ-58: primeiro login vindo de um IP que esta conta ainda não usou
    total = db.scalar(select(func.count()).select_from(Session).where(Session.user_id == user.id))
    same_ip = db.scalar(select(func.count()).select_from(Session)
                        .where(Session.user_id == user.id, Session.ip == ip))
    if total and not same_ip:
        audit.record(db, "login_new_ip", "alert", ip, ua, user.id)

    sess = Session(user_id=user.id, ip=ip, user_agent=ua)
    db.add(sess)
    db.flush()
    raw, digest = tokens.new_refresh_token()
    db.add(RefreshToken(session_id=sess.id, user_id=user.id, token_hash=digest,
                        expires_at=now + timedelta(days=s.refresh_token_days)))
    access, _, _ = tokens.create_access_token(user.id, sess.id, ip, ua, now)
    audit.record(db, "token_issued", "success", ip, ua, user.id)
    db.commit()
    return access, raw


def revoke_session(db: DbSession, user_id: uuid.UUID, session_id: uuid.UUID) -> bool:
    now = _now()
    sess = db.get(Session, session_id)
    if sess is None or sess.user_id != user_id:
        return False
    if sess.revoked_at is None:
        sess.revoked_at = now
    db.execute(update(RefreshToken)
               .where(RefreshToken.session_id == session_id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now))  # REQ-23
    return True


def revoke_all_sessions(db: DbSession, user_id: uuid.UUID) -> None:
    now = _now()
    db.execute(update(Session).where(Session.user_id == user_id, Session.revoked_at.is_(None))
               .values(revoked_at=now))
    db.execute(update(RefreshToken)
               .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now))


def rotate(db: DbSession, raw: str, ip: str, ua: str) -> tuple[str, str]:
    """Troca o refresh token por um par novo. Cada token vale uma vez (REQ-29)."""
    s = get_settings()
    now = _now()
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == tokens.hash_refresh(raw)))
    if rt is None:
        raise _invalid_refresh()

    if rt.used_at is not None:  # REQ-30: o mesmo token duas vezes, então alguém mais o tem
        revoke_all_sessions(db, rt.user_id)
        audit.record(db, "refresh_reuse", "failure", ip, ua, rt.user_id)
        db.commit()
        raise _invalid_refresh()

    sess = db.get(Session, rt.session_id)
    if rt.revoked_at or _aware(rt.expires_at) <= now or sess is None or sess.revoked_at:
        raise _invalid_refresh()

    rt.used_at = now
    new_raw, digest = tokens.new_refresh_token()
    db.add(RefreshToken(session_id=sess.id, user_id=rt.user_id, token_hash=digest,
                        expires_at=now + timedelta(days=s.refresh_token_days)))
    access, _, _ = tokens.create_access_token(rt.user_id, sess.id, ip, ua, now)
    audit.record(db, "token_issued", "success", ip, ua, rt.user_id)
    db.commit()
    return access, new_raw


def _denylist(db: DbSession, claims: dict) -> None:
    exp = datetime.fromtimestamp(claims["exp"], timezone.utc)  # REQ-21: expira com o token
    db.merge(TokenDenylist(jti=claims["jti"], expires_at=exp))


def logout(db: DbSession, user_id: uuid.UUID, claims: dict, session_id: uuid.UUID,
           ip: str, ua: str) -> None:
    _denylist(db, claims)
    revoke_session(db, user_id, session_id)
    db.execute(delete(TokenDenylist).where(TokenDenylist.expires_at < _now()))  # limpeza
    audit.record(db, "logout", "success", ip, ua, user_id)
    db.commit()


def logout_all(db: DbSession, user_id: uuid.UUID, claims: dict, ip: str, ua: str) -> None:
    _denylist(db, claims)
    revoke_all_sessions(db, user_id)
    audit.record(db, "logout_all", "success", ip, ua, user_id)
    db.commit()
