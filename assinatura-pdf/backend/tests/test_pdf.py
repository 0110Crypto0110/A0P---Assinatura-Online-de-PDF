import pytest

pytest.importorskip("pyhanko")

PWD = "Abcdef123456!"
USER = {"name": "José da Silva", "email": "jose@example.com", "password": PWD}


def make_pdf(extra: bytes = b"") -> bytes:
    objs = [b"<< /Type /Catalog /Pages 2 0 R " + extra + b">>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for o in offs:
        out += f"{o:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode()
    return out


def token(client):
    client.post("/api/v1/auth/register", json=USER)
    r = client.post("/api/v1/auth/login", json={"email": USER["email"], "password": PWD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def sign(client, headers, pdf):
    return client.post("/api/v1/documents/sign", headers=headers,
                       files={"file": ("a.pdf", pdf, "application/pdf")},
                       data={"page": "1", "x": "50", "y": "50"})


def verify(client, pdf):
    return client.post("/api/v1/verify", files={"file": ("a.pdf", pdf, "application/pdf")})


def test_sign_then_verify_then_tamper(client):
    h = token(client)
    r = sign(client, h, make_pdf())
    assert r.status_code == 200 and r.content.startswith(b"%PDF-")
    signed = r.content

    ok = verify(client, signed).json()
    assert ok["result"] == "integro" and ok["signer"] == "José da Silva"

    assert verify(client, signed + b"\n% adulterado").json()["result"] == "adulterado"
    assert verify(client, make_pdf()).json()["result"] == "nao_encontrada"


def test_upload_rules(client):
    h = token(client)
    r = sign(client, h, b"nao e um pdf")
    assert r.status_code == 400 and r.json()["code"] == "DOC_001"        # REQ-60
    r = sign(client, h, make_pdf(b"/OpenAction << /S /JavaScript /JS (x) >> "))
    assert r.status_code == 400 and r.json()["code"] == "DOC_004"        # REQ-63
    assert sign(client, {}, make_pdf()).status_code == 401
