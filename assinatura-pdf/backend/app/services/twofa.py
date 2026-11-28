"""Ativação e uso do 2FA com TOTP e códigos de recuperação (REQ-11 a REQ-16)."""
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DbSession

from app.core import crypto, totp
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.passwords import verify_password
from app.db.models import AuditLog, RecoveryCode, User
from app.services import audit

RECOVERY_CODES = 10
ALERT_AFTER = 3  # REQ-16: avisa a partir da terceira falha em 10 minutos


def _secret(user: User) -> bytes:
    return crypto.decrypt(user.totp_secret_enc)


def _recovery_hash(code: str) -> str:
    return crypto.keyed_hash(code.strip().lower(), "recovery")


def setup(db: DbSession, user: User) -> dict:
    if user.totp_enabled:
        raise AppError("AUTH_007", "O 2FA já está ativado.", 400)
    secret = totp.generate_secret()
    user.totp_secret_enc = crypto.encrypt(secret)  # REQ-12
    db.commit()
    return {"secret": totp.to_base32(secret),
            "otpauth_uri": totp.provisioning_uri(secret, user.email, get_settings().rp_name)}


def enable(db: DbSession, user: User, code: str, ip: str, ua: str) -> list[str]:
    if user.totp_enabled or not user.totp_secret_enc:
        raise AppError("AUTH_007", "Inicie a configuração do 2FA primeiro.", 400)
    if not totp.verify(_secret(user), code.strip()):
        raise AppError("AUTH_006", "Código inválido.", 400)
    user.totp_enabled = True
    codes = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}"
             for _ in range(RECOVERY_CODES)]
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    for c in codes:
        db.add(RecoveryCode(user_id=user.id, code_hash=_recovery_hash(c)))  # REQ-14
    audit.record(db, "2fa_enable", "success", ip, ua, user.id)
    db.commit()
    return codes  # única vez em que aparecem em claro


def _use_recovery(db: DbSession, user: User, code: str) -> bool:
    rc = db.scalar(select(RecoveryCode).where(
        RecoveryCode.user_id == user.id, RecoveryCode.code_hash == _recovery_hash(code),
        RecoveryCode.used_at.is_(None)))
    if rc is None:
        return False
    rc.used_at = datetime.now(timezone.utc)
    return True


def verify_login_code(db: DbSession, user: User, code: str, ip: str, ua: str) -> bool:
    code = code.strip()
    if code.isdigit() and len(code) == 6:
        ok = totp.verify(_secret(user), code)
    else:
        ok = _use_recovery(db, user, code)
    if ok:
        audit.record(db, "totp", "success", ip, ua, user.id)
        db.commit()
        return True

    audit.record(db, "totp_invalid", "failure", ip, ua, user.id)  # REQ-16
    db.flush()
    since = datetime.now(timezone.utc) - timedelta(minutes=10)
    failures = db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.user_id == user.id, AuditLog.action == "totp_invalid", AuditLog.ts >= since))
    if failures and failures % ALERT_AFTER == 0:
        audit.record(db, "totp_alert", "alert", ip, ua, user.id)
    db.commit()
    return False


def disable(db: DbSession, user: User, password: str, code: str, ip: str, ua: str) -> None:
    if not user.totp_enabled:
        raise AppError("AUTH_007", "O 2FA não está ativado.", 400)
    if not verify_password(user.password_hash, password) or not verify_login_code(db, user, code, ip, ua):
        raise AppError("AUTH_006", "Senha ou código inválidos.", 400)
    user.totp_enabled = False
    user.totp_secret_enc = None
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    audit.record(db, "2fa_disable", "success", ip, ua, user.id)
    db.commit()
