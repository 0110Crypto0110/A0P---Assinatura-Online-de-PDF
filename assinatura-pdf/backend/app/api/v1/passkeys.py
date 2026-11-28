import uuid

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth
from app.api.v1.common import meta, set_refresh_cookie, token_body
from app.core.errors import AppError
from app.core.rate_limit import passkey_ip_limiter
from app.db.session import get_db
from app.services import passkeys, sessions

router = APIRouter(tags=["passkeys"])


class RegisterVerifyIn(BaseModel):
    challenge_id: str = Field(max_length=64)
    credential: dict
    name: str = Field(default="", max_length=100)


class LoginVerifyIn(BaseModel):
    challenge_id: str = Field(max_length=64)
    credential: dict


class RenameIn(BaseModel):
    name: str = Field(max_length=100)


@router.post("/passkeys/register/options")
def reg_options(ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    return passkeys.register_options(db, ctx.user)


@router.post("/passkeys/register/verify", status_code=201)
def reg_verify(body: RegisterVerifyIn, ctx: AuthContext = Depends(get_auth),
               db: DbSession = Depends(get_db)):
    pk = passkeys.register_verify(db, ctx.user, body.challenge_id, body.credential,
                                  body.name, ctx.ip, ctx.ua)
    return {"id": str(pk.id), "name": pk.name}


@router.get("/passkeys")
def list_passkeys(ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    return passkeys.list_passkeys(db, ctx.user)  # REQ-10


@router.put("/passkeys/{passkey_id}")
def rename(passkey_id: uuid.UUID, body: RenameIn, ctx: AuthContext = Depends(get_auth),
           db: DbSession = Depends(get_db)):
    passkeys.rename(db, ctx.user, passkey_id, body.name)
    return {"status": "ok"}


@router.delete("/passkeys/{passkey_id}")
def revoke(passkey_id: uuid.UUID, ctx: AuthContext = Depends(get_auth),
           db: DbSession = Depends(get_db)):
    passkeys.revoke(db, ctx.user, passkey_id, ctx.ip, ctx.ua)
    return {"status": "ok"}


@router.post("/auth/passkey/options")
def login_options(request: Request, db: DbSession = Depends(get_db)):
    if not passkey_ip_limiter.hit(meta(request)[0]):
        raise AppError("RATE_001", "Muitas tentativas. Tente novamente em instantes.", 429)
    return passkeys.auth_options(db)


@router.post("/auth/passkey/verify")
def login_verify(body: LoginVerifyIn, request: Request, response: Response,
                 db: DbSession = Depends(get_db)):
    ip, ua = meta(request)
    if not passkey_ip_limiter.hit(ip):
        raise AppError("RATE_001", "Muitas tentativas. Tente novamente em instantes.", 429)
    user = passkeys.auth_verify(db, body.challenge_id, body.credential, ip, ua)
    access, refresh = sessions.issue_session(db, user, ip, ua)  # a passkey dispensa senha e TOTP
    set_refresh_cookie(response, refresh)
    return token_body(access)
