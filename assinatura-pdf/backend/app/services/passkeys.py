"""Passkeys (WebAuthn/FIDO2): registro, autenticação e gerência (REQ-06 a REQ-10)."""
import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession
from webauthn import (generate_authentication_options, generate_registration_options,
                      options_to_json, verify_authentication_response,
                      verify_registration_response)
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                      ResidentKeyRequirement, UserVerificationRequirement)

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import Passkey, User, WebauthnChallenge
from app.services import audit

CHALLENGE_MINUTES = 5


def counter_ok(stored: int, received: int) -> bool:
    """REQ-08. Zero nos dois lados: passkey sincronizada, sem contador para comparar.
    Caso contrário o valor recebido precisa ser maior (senão, possível clonagem)."""
    if stored == 0 and received == 0:
        return True
    return received > stored


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _fail(msg: str = "Falha na autenticação com passkey.") -> AppError:
    return AppError("AUTH_008", msg, 400)


def _store(db: DbSession, purpose: str, user_id, challenge: bytes) -> uuid.UUID:
    ch = WebauthnChallenge(user_id=user_id, purpose=purpose, challenge=challenge,
                           expires_at=datetime.now(timezone.utc) + timedelta(minutes=CHALLENGE_MINUTES))
    db.add(ch)
    db.commit()
    return ch.id


def _consume(db: DbSession, challenge_id: str, purpose: str, user_id=None) -> bytes:
    """Cada desafio vale uma vez."""
    try:
        ch = db.get(WebauthnChallenge, uuid.UUID(challenge_id))
    except ValueError:
        raise _fail()
    if ch is None or ch.purpose != purpose or (user_id is not None and ch.user_id != user_id):
        raise _fail()
    value, expired = ch.challenge, _aware(ch.expires_at) <= datetime.now(timezone.utc)
    db.delete(ch)
    db.commit()
    if expired:
        raise _fail()
    return value


def register_options(db: DbSession, user: User) -> dict:
    s = get_settings()
    existing = db.scalars(select(Passkey).where(Passkey.user_id == user.id,
                                                Passkey.revoked_at.is_(None))).all()
    opts = generate_registration_options(
        rp_id=s.rp_id, rp_name=s.rp_name,                      # REQ-09
        user_id=user.id.bytes, user_name=user.email, user_display_name=user.name,
        exclude_credentials=[PublicKeyCredentialDescriptor(id=p.credential_id) for p in existing],
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.REQUIRED))
    return {"challenge_id": str(_store(db, "reg", user.id, opts.challenge)),
            "options": json.loads(options_to_json(opts))}


def register_verify(db: DbSession, user: User, challenge_id: str, credential: dict,
                    name: str, ip: str, ua: str) -> Passkey:
    s = get_settings()
    challenge = _consume(db, challenge_id, "reg", user.id)
    try:
        v = verify_registration_response(
            credential=credential, expected_challenge=challenge, expected_rp_id=s.rp_id,
            expected_origin=s.cors_origin_list, require_user_verification=True)
    except Exception:
        raise _fail("Não foi possível registrar a passkey.")
    pk = Passkey(user_id=user.id, credential_id=v.credential_id, public_key=v.credential_public_key,
                 counter=v.sign_count, aaguid=str(v.aaguid)[:36], name=name.strip()[:100])  # REQ-07
    db.add(pk)
    audit.record(db, "passkey_add", "success", ip, ua, user.id)
    db.commit()
    return pk


def auth_options(db: DbSession) -> dict:
    s = get_settings()
    opts = generate_authentication_options(rp_id=s.rp_id,
                                           user_verification=UserVerificationRequirement.REQUIRED)
    return {"challenge_id": str(_store(db, "auth", None, opts.challenge)),
            "options": json.loads(options_to_json(opts))}


def auth_verify(db: DbSession, challenge_id: str, credential: dict, ip: str, ua: str) -> User:
    s = get_settings()
    challenge = _consume(db, challenge_id, "auth")
    try:
        cred_id = base64url_to_bytes(credential["id"])
    except Exception:
        raise _fail()
    pk = db.scalar(select(Passkey).where(Passkey.credential_id == cred_id,
                                         Passkey.revoked_at.is_(None)))
    if pk is None:
        audit.record(db, "login", "failure", ip, ua)
        db.commit()
        raise _fail()
    try:
        v = verify_authentication_response(
            credential=credential, expected_challenge=challenge, expected_rp_id=s.rp_id,
            expected_origin=s.cors_origin_list, credential_public_key=pk.public_key,
            credential_current_sign_count=pk.counter, require_user_verification=True)
        ok = counter_ok(pk.counter, v.new_sign_count)  # REQ-08
    except Exception:
        ok = False
    if not ok:
        audit.record(db, "login", "failure", ip, ua, pk.user_id)
        db.commit()
        raise _fail()
    pk.counter = v.new_sign_count
    audit.record(db, "login", "success", ip, ua, pk.user_id)
    db.commit()
    return db.get(User, pk.user_id)


def list_passkeys(db: DbSession, user: User) -> list[dict]:
    rows = db.scalars(select(Passkey).where(Passkey.user_id == user.id,
                                            Passkey.revoked_at.is_(None))
                      .order_by(Passkey.created_at.desc())).all()
    return [{"id": str(p.id), "name": p.name, "aaguid": p.aaguid,
             "created_at": p.created_at.isoformat()} for p in rows]


def _owned(db: DbSession, user: User, passkey_id: uuid.UUID) -> Passkey:
    pk = db.get(Passkey, passkey_id)
    if pk is None or pk.user_id != user.id or pk.revoked_at is not None:
        raise AppError("AUTH_009", "Dispositivo não encontrado.", 404)
    return pk


def rename(db: DbSession, user: User, passkey_id: uuid.UUID, name: str) -> None:
    _owned(db, user, passkey_id).name = name.strip()[:100]
    db.commit()


def revoke(db: DbSession, user: User, passkey_id: uuid.UUID, ip: str, ua: str) -> None:
    _owned(db, user, passkey_id).revoked_at = datetime.now(timezone.utc)
    audit.record(db, "passkey_revoke", "success", ip, ua, user.id)
    db.commit()
