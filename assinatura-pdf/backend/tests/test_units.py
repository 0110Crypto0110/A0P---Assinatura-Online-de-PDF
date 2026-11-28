import zlib

import pytest

from app.core import totp
from app.pdf.worker import has_javascript


def test_hotp_rfc4226_vector():
    assert totp.hotp(b"12345678901234567890", 0) == "755224"


def test_totp_rfc6238_vector_and_window():
    secret = b"12345678901234567890"
    assert totp.totp_at(secret, 59, digits=8) == "94287082"
    assert totp.verify(secret, totp.totp_at(secret, 60), now=59)       # janela seguinte
    assert not totp.verify(secret, totp.totp_at(secret, 300), now=59)  # fora da tolerância


def test_secret_has_160_bits():
    assert len(totp.generate_secret()) * 8 >= 160


def test_counter_validation_req08():
    passkeys = pytest.importorskip("app.services.passkeys")
    assert passkeys.counter_ok(0, 0)        # passkey sincronizada
    assert passkeys.counter_ok(5, 6)
    assert not passkeys.counter_ok(5, 5)    # possível clonagem
    assert not passkeys.counter_ok(5, 3)


def test_javascript_detection():
    assert has_javascript(b"%PDF-1.4\n1 0 obj << /S /JavaScript /JS (app.alert(1)) >> endobj")
    packed = b"stream\n" + zlib.compress(b"<< /JS (x) >>") + b"\nendstream"
    assert has_javascript(b"%PDF-1.4\n" + packed)
    clean = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\nstream\n/JS\nendstream"
    assert not has_javascript(clean)
