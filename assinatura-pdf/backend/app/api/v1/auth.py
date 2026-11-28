import re
import uuid

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth
from app.api.v1.common import (clear_refresh_cookie, COOKIE, meta, set_refresh_cookie, token_body)
from app.core import tokens
from app.core.errors import AppError
from app.core.passwords import check_policy, hash_password, verify_password
from app.core.rate_limit import login_account_limiter, login_ip_limiter, totp_limiter
from app.db.models import User
from app.db.session import get_db
from app.services import audit, auth, sessions, twofa
from datetime import datetime, timezone

router = APIRouter(prefix="/auth", tags=["auth"])

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _strong(v: str) -> str:
    problems = check_policy(v)  # REQ-01
    if problems:
        raise ValueError("senha fraca: " + "; ".join(problems))
    return v


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(max_length=128)  # teto evita DoS com Argon2

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()  # REQ-64: texto puro, sem marcação nem caracteres de controle
        if len(v) < 2 or _CONTROL.search(v) or any(c in v for c in "<>&\"'`"):
            raise ValueError("nome contém caracteres não permitidos")
        return v

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _strong(v)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class TotpLoginIn(BaseModel):
    challenge: str = Field(max_length=2048)
    code: str = Field(max_length=32)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(max_length=1024)
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _strong(v)


def _finish_login(db: DbSession, user: User, ip: str, ua: str, response: Response) -> dict:
    access, refresh = sessions.issue_session(db, user, ip, ua)
    set_refresh_cookie(response, refresh)
    return token_body(access)


@router.post("/register", status_code=201)
def register(body: RegisterIn, db: DbSession = Depends(get_db)):
    user = auth.register(db, body.name, str(body.email).strip().lower(), body.password)
    return {"id": str(user.id), "name": user.name, "email": user.email}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: DbSession = Depends(get_db)):
    ip, ua = meta(request)
    email = body.email.strip().lower()
    if not login_ip_limiter.hit(ip) or not login_account_limiter.hit(email):  # REQ-05
        raise AppError("RATE_001", "Muitas tentativas. Tente novamente em instantes.", 429)
    user = auth.authenticate(db, email, body.password, ip, ua)
    if user.totp_enabled:  # REQ-15: nenhum token sai antes do segundo fator
        return {"status": "totp_required", "challenge": tokens.create_challenge_token(user.id)}
    return _finish_login(db, user, ip, ua, response)


@router.post("/login/totp")
def login_totp(body: TotpLoginIn, request: Request, response: Response,
               db: DbSession = Depends(get_db)):
    ip, ua = meta(request)
    if not login_ip_limiter.hit(ip):
        raise AppError("RATE_001", "Muitas tentativas. Tente novamente em instantes.", 429)
    claims = tokens.decode_token(body.challenge, "2fa")
    user = db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.totp_enabled:
        raise AppError("AUTH_003", "Token inválido, expirado ou revogado.", 401)
    if not totp_limiter.hit(str(user.id)):
        raise AppError("RATE_001", "Muitas tentativas. Tente novamente em instantes.", 429)
    if not twofa.verify_login_code(db, user, body.code, ip, ua):
        raise AppError("AUTH_006", "Código inválido.", 401)
    return _finish_login(db, user, ip, ua, response)


@router.post("/refresh")
def refresh(request: Request, response: Response, db: DbSession = Depends(get_db)):
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise AppError("AUTH_004", "Sessão expirada. Entre novamente.", 401)
    ip, ua = meta(request)
    access, new_raw = sessions.rotate(db, raw, ip, ua)  # REQ-29, REQ-30
    set_refresh_cookie(response, new_raw)
    return token_body(access)


@router.post("/logout")
def logout(response: Response, ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    sessions.logout(db, ctx.user.id, ctx.claims, ctx.session.id, ctx.ip, ctx.ua)
    clear_refresh_cookie(response)
    return {"status": "ok"}


@router.post("/logout-all")
def logout_all(response: Response, ctx: AuthContext = Depends(get_auth),
               db: DbSession = Depends(get_db)):
    sessions.logout_all(db, ctx.user.id, ctx.claims, ctx.ip, ctx.ua)  # REQ-57
    clear_refresh_cookie(response)
    return {"status": "ok"}


@router.post("/password")
def change_password(body: PasswordChangeIn, response: Response,
                    ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    user = ctx.user
    if not verify_password(user.password_hash, body.current_password):
        audit.record(db, "password_change", "failure", ctx.ip, ctx.ua, user.id)
        db.commit()
        raise AppError("AUTH_005", "Senha atual incorreta.", 400)
    user.password_hash = hash_password(body.new_password)
    user.password_changed_at = datetime.now(timezone.utc)  # derruba tokens antigos (REQ-25)
    sessions.revoke_all_sessions(db, user.id)
    audit.record(db, "password_change", "success", ctx.ip, ctx.ua, user.id)
    db.commit()
    clear_refresh_cookie(response)
    return {"status": "ok"}
