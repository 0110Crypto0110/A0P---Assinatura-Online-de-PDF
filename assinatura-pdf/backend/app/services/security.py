"""Atividade de segurança da conta mostrada ao usuário (REQ-58)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.db.models import AuditLog, User

SECURITY_ACTIONS = ["login_new_ip", "2fa_enable", "2fa_disable", "password_change",
                    "totp_alert", "ip_mismatch", "refresh_reuse"]


def activity(db: DbSession, user: User, limit: int = 50) -> list[dict]:
    rows = db.scalars(select(AuditLog).where(
        AuditLog.user_id == user.id, AuditLog.action.in_(SECURITY_ACTIONS))
        .order_by(AuditLog.id.desc()).limit(limit)).all()
    return [{"id": r.id, "action": r.action, "ts": r.ts.isoformat(), "ip": r.ip,
             "new": r.id > (user.security_seen_id or 0)} for r in rows]  # em destaque se não visto


def mark_seen(db: DbSession, user: User) -> None:
    user.security_seen_id = db.scalar(
        select(func.coalesce(func.max(AuditLog.id), 0)).where(AuditLog.user_id == user.id)) or 0
    db.commit()
