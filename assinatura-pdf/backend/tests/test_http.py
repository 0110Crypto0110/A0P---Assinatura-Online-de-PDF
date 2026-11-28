from fastapi.testclient import TestClient

from app.main import create_app

client = TestClient(create_app())
ORIGIN = "http://localhost:5173"


def test_security_headers_present():
    r = client.get("/api/v1/health")
    for h in ["Content-Security-Policy", "Strict-Transport-Security", "X-Frame-Options",
              "X-Content-Type-Options", "Referrer-Policy", "Permissions-Policy"]:
        assert h in r.headers
    assert r.headers["X-XSS-Protection"] == "0"
    assert r.headers["Cache-Control"] == "no-store"


def test_preflight_ok_for_allowed_origin():
    r = client.options("/api/v1/health", headers={
        "Origin": ORIGIN, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Authorization"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert r.headers["access-control-max-age"] == "600"


def test_preflight_rejected_for_unknown_origin():
    r = client.options("/api/v1/health", headers={
        "Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert r.status_code == 400


def test_standard_error_object():
    r = client.get("/api/v1/nao-existe")
    assert r.status_code == 404
    assert {"code", "message", "timestamp"} <= r.json().keys()
