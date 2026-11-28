import base64
import time

from app.core import totp

PWD = "Abcdef123456!"
USER = {"name": "Maria Silva", "email": "maria@example.com", "password": PWD}
ORIGIN = {"Origin": "http://localhost:5173"}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def login(client, password=PWD):
    client.cookies.clear()  # o navegador sempre envia Origin; o cliente de teste não
    return client.post("/api/v1/auth/login", json={"email": USER["email"], "password": password})


def start(client):
    client.post("/api/v1/auth/register", json=USER)
    r = login(client)
    return r.json()["access_token"]


def test_login_sets_cookie_and_never_returns_refresh_in_body(client):
    client.post("/api/v1/auth/register", json=USER)
    r = login(client)
    assert "refresh" not in r.text.replace("refresh_token=", "")
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie


def test_access_token_required(client):
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers=bearer("lixo")).status_code == 401


def test_refresh_rotation_and_reuse_detection(client):
    access1 = start(client)
    old = client.cookies.get("refresh_token")
    r = client.post("/api/v1/auth/refresh", headers=ORIGIN)  # REQ-29
    assert r.status_code == 200
    access2 = r.json()["access_token"]
    assert client.cookies.get("refresh_token") != old
    assert client.get("/api/v1/me", headers=bearer(access2)).status_code == 200

    client.cookies.clear()  # alguém reapresenta o token antigo (REQ-30)
    r = client.post("/api/v1/auth/refresh", headers={**ORIGIN, "Cookie": f"refresh_token={old}"})
    assert r.status_code == 401
    assert client.get("/api/v1/me", headers=bearer(access2)).status_code == 401  # a família caiu
    assert client.get("/api/v1/me", headers=bearer(access1)).status_code == 401


def test_logout_puts_token_on_denylist(client):
    access = start(client)
    assert client.get("/api/v1/me", headers=bearer(access)).status_code == 200
    assert client.post("/api/v1/auth/logout", headers={**bearer(access), **ORIGIN}).status_code == 200
    assert client.get("/api/v1/me", headers=bearer(access)).status_code == 401  # REQ-22
    assert client.post("/api/v1/auth/refresh", headers=ORIGIN).status_code == 401  # REQ-23


def test_csrf_blocks_foreign_origin_and_missing_origin_with_cookie(client):
    start(client)
    r = client.post("/api/v1/auth/refresh", headers={"Origin": "http://evil.example"})
    assert r.status_code == 403 and r.json()["code"] == "CSRF_001"
    assert client.post("/api/v1/auth/refresh").status_code == 403  # cookie sem Origin


def test_password_change_invalidates_old_tokens(client):
    access = start(client)
    new = "Novasenha1234!"
    r = client.post("/api/v1/auth/password", headers={**bearer(access), **ORIGIN},
                    json={"current_password": PWD, "new_password": new})
    assert r.status_code == 200
    assert client.get("/api/v1/me", headers=bearer(access)).status_code == 401  # REQ-25
    assert login(client, new).status_code == 200


def test_sessions_list_and_revoke(client):
    access = start(client)
    sessions = client.get("/api/v1/sessions", headers=bearer(access)).json()
    assert len(sessions) == 1 and sessions[0]["current"]
    r = client.delete(f"/api/v1/sessions/{sessions[0]['id']}", headers={**bearer(access), **ORIGIN})
    assert r.status_code == 200
    assert client.get("/api/v1/me", headers=bearer(access)).status_code == 401  # REQ-28


def test_totp_flow_with_recovery_codes(client):
    access = start(client)
    r = client.post("/api/v1/2fa/setup", headers={**bearer(access), **ORIGIN})
    b32 = r.json()["secret"]
    assert r.json()["otpauth_uri"].startswith("otpauth://totp/")
    secret = base64.b32decode(b32 + "=" * (-len(b32) % 8))
    r = client.post("/api/v1/2fa/enable", json={"code": totp.totp_at(secret, time.time())},
                    headers={**bearer(access), **ORIGIN})
    codes = r.json()["recovery_codes"]
    assert len(codes) == 10

    r = login(client)  # REQ-15: sem token antes do segundo fator
    assert r.json()["status"] == "totp_required" and "access_token" not in r.json()
    challenge = r.json()["challenge"]
    assert client.get("/api/v1/me", headers=bearer(challenge)).status_code == 401  # não serve como access token

    bad = client.post("/api/v1/auth/login/totp", json={"challenge": challenge, "code": "000000"})
    assert bad.status_code == 401
    ok = client.post("/api/v1/auth/login/totp",
                     json={"challenge": challenge, "code": totp.totp_at(secret, time.time())})
    assert ok.status_code == 200 and ok.json()["access_token"]

    ch2 = login(client).json()["challenge"]
    assert client.post("/api/v1/auth/login/totp", json={"challenge": ch2, "code": codes[0]}).status_code == 200
    ch3 = login(client).json()["challenge"]
    assert client.post("/api/v1/auth/login/totp", json={"challenge": ch3, "code": codes[0]}).status_code == 401
