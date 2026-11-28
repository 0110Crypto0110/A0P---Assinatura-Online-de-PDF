"""TOTP conforme a RFC 6238 (REQ-11, REQ-12). SHA-1, 6 dígitos, janela de 30 s."""
import base64
import hmac
import secrets
import struct
import time
from urllib.parse import quote

STEP = 30


def generate_secret() -> bytes:
    return secrets.token_bytes(20)  # 160 bits (REQ-12)


def to_base32(secret: bytes) -> str:
    return base64.b32encode(secret).decode().rstrip("=")


def hotp(secret: bytes, counter: int, digits: int = 6) -> str:
    digest = hmac.new(secret, struct.pack(">Q", counter), "sha1").digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits)


def totp_at(secret: bytes, timestamp: float, digits: int = 6) -> str:
    return hotp(secret, int(timestamp // STEP), digits)


def verify(secret: bytes, code: str, now: float | None = None, window: int = 1) -> bool:
    """Aceita a janela atual e uma para cada lado (REQ-11)."""
    now = time.time() if now is None else now
    ok = False
    for offset in range(-window, window + 1):
        expected = totp_at(secret, now + offset * STEP)
        ok |= hmac.compare_digest(expected, code)
    return ok


def provisioning_uri(secret: bytes, email: str, issuer: str) -> str:
    return (f"otpauth://totp/{quote(issuer)}:{quote(email)}"
            f"?secret={to_base32(secret)}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period={STEP}")
