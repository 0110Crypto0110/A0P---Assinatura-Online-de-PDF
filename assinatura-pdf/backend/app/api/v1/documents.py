from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth
from app.api.v1.common import meta
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import sign_user_limiter, verify_ip_limiter
from app.db.session import get_db
from app.services import documents

router = APIRouter(tags=["documents"])


def _read(file: UploadFile) -> bytes:
    limit = get_settings().max_upload_bytes
    data = file.file.read(limit + 1)  # nunca lê mais que o limite (REQ-61); só em memória
    documents.check_upload(data)      # tamanho e magic number (REQ-60, REQ-61)
    return data


@router.post("/documents/sign")
def sign(request: Request, file: UploadFile = File(...), page: int = Form(..., ge=1, le=10000),
         x: float = Form(..., ge=0, le=5000), y: float = Form(..., ge=0, le=5000),
         ctx: AuthContext = Depends(get_auth), db: DbSession = Depends(get_db)):
    if not sign_user_limiter.hit(str(ctx.user.id)):
        raise AppError("RATE_001", "Muitas tentativas. Tente novamente em instantes.", 429)
    signed, sig_id = documents.sign_document(db, ctx.user, _read(file), page, x, y, ctx.ip, ctx.ua)
    return Response(content=signed, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="assinado.pdf"',  # nunca reflete o nome enviado
        "X-Signature-Id": str(sig_id)})


@router.post("/verify")  # pública
def verify(request: Request, file: UploadFile = File(...), db: DbSession = Depends(get_db)):
    ip, ua = meta(request)
    if not verify_ip_limiter.hit(ip):  # REQ-53
        raise AppError("RATE_001", "Muitas tentativas. Tente novamente em instantes.", 429)
    return documents.verify_document(db, _read(file), ip, ua)
