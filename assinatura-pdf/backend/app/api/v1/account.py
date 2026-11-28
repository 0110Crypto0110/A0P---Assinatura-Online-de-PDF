"""Perfil, 2FA, sessões ativas e atividade de segurança."""
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth
from app.core.errors import AppError
from app.db.models import Session
from app.db.session import get_db
from app.services import audit, security, sessions, twofa

router = APIRouter(tags=["account"])


@router.get("/me")
def me(ctx: AuthContext = Depends(get_auth)):
    u = ctx.user
    return {"id": str(u.id), "name": u.name, "email": u.email, "totp_enabled": u.totp_enabled}


class CodeIn(BaseModel):
    code: str = Field(max_length=32)


class DisableIn(CodeIn):
    password: str = Field(max_length=1024)


@router.post("/2fa/setup")
def twofa_setup(ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    return twofa.setup(db, ctx.user)  # o frontend desenha o QR Code (REQ-13)


@router.post("/2fa/enable")
def twofa_enable(body: CodeIn, ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    return {"recovery_codes": twofa.enable(db, ctx.user, body.code, ctx.ip, ctx.ua)}


@router.post("/2fa/disable")
def twofa_disable(body: DisableIn, ctx: AuthContext = Depends(get_auth),
                  db: DbSession = Depends(get_db)):
    twofa.disable(db, ctx.user, body.password, body.code, ctx.ip, ctx.ua)
    return {"status": "ok"}


@router.get("/sessions")
def list_sessions(ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    rows = db.scalars(select(Session).where(Session.user_id == ctx.user.id)
                      .order_by(Session.created_at.desc()).limit(50)).all()
    return [{"id": str(r.id), "ip": r.ip, "user_agent": r.user_agent,
             "created_at": r.created_at.isoformat(), "revoked": r.revoked_at is not None,
             "current": r.id == ctx.session.id} for r in rows]


@router.delete("/sessions/{session_id}")
def revoke_one(session_id: uuid.UUID, ctx: AuthContext = Depends(get_auth),
               db: DbSession = Depends(get_db)):
    if not sessions.revoke_session(db, ctx.user.id, session_id):
        raise AppError("AUTH_010", "Sessão não encontrada.", 404)
    audit.record(db, "session_revoke", "success", ctx.ip, ctx.ua, ctx.user.id)
    db.commit()
    return {"status": "ok"}


@router.get("/security/activity")
def security_activity(ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    return security.activity(db, ctx.user)


@router.post("/security/activity/seen")
def security_seen(ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    security.mark_seen(db, ctx.user)
    return {"status": "ok"}
