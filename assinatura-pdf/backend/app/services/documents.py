"""Assinatura e verificação de PDFs (REQ-45 a REQ-54, REQ-60, REQ-61)."""
import base64
import json
import uuid
from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization
from cryptography.x509 import load_pem_x509_certificate
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core import crypto
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import Signature, User
from app.services import audit, sandbox


def check_upload(data: bytes) -> None:
    if len(data) > get_settings().max_upload_bytes:  # REQ-61
        raise AppError("DOC_002", "O arquivo excede o tamanho máximo permitido.", 413)
    if not data.startswith(b"%PDF-"):                 # REQ-60
        raise AppError("DOC_001", "O arquivo enviado não é um PDF.", 400)


def sign_document(db: DbSession, user: User, pdf: bytes, page: int, x: float, y: float,
                  ip: str, ua: str) -> tuple[bytes, uuid.UUID]:
    check_upload(pdf)
    if not user.private_key_enc or not user.certificate_pem:
        raise AppError("DOC_003", "Esta conta não tem chaves de assinatura.", 400)

    sig_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    original_hash = crypto.sha256_hex(pdf)
    cert_der = load_pem_x509_certificate(user.certificate_pem.encode()).public_bytes(
        serialization.Encoding.DER)
    header = {  # a chave privada só trafega para o worker, pela entrada padrão (REQ-59)
        "key_der": base64.b64encode(crypto.decrypt(user.private_key_enc)).decode(),
        "cert_der": base64.b64encode(cert_der).decode(),
        "name": user.name, "page": page, "x": x, "y": y, "sig_id": str(sig_id),
        "doc_hash": original_hash, "ts": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
    }
    signed = sandbox.run("sign", header, pdf)

    db.add(Signature(id=sig_id, user_id=user.id, original_sha256=original_hash,
                     signed_sha256=crypto.sha256_hex(signed), ip=ip, page=page, x=x, y=y,
                     created_at=now))  # REQ-48, REQ-49
    audit.record(db, "sign", "success", ip, ua, user.id)
    db.commit()
    return signed, sig_id


def verify_document(db: DbSession, pdf: bytes, ip: str, ua: str) -> dict:
    check_upload(pdf)
    digest = crypto.sha256_hex(pdf)
    report = json.loads(sandbox.run("verify", {}, pdf))

    out = {"result": "nao_encontrada", "message": "Assinatura não encontrada."}
    if report["found"]:
        record = None
        if report["all_ok"]:  # REQ-50
            record = db.scalar(select(Signature).where(Signature.signed_sha256 == digest))  # REQ-51
        if record:
            signer = db.get(User, record.user_id)
            out = {"result": "integro", "message": "Documento íntegro.",
                   "signer": signer.name if signer else None,
                   "signed_at": record.created_at.isoformat(), "signature_id": str(record.id)}
        else:
            out = {"result": "adulterado", "message": "Documento adulterado."}  # REQ-52

    audit.record(db, "verify", out["result"], ip, ua)
    db.commit()  # o PDF enviado fica só em memória e é descartado (REQ-54)
    return out
