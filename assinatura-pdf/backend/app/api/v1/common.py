from fastapi import Request, Response

from app.core.config import get_settings

COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def meta(request: Request) -> tuple[str, str]:
    ip = request.client.host if request.client else "unknown"  # atrás de proxy, configure o uvicorn
    return ip, request.headers.get("user-agent", "")[:512]


def set_refresh_cookie(response: Response, raw: str) -> None:
    s = get_settings()
    response.set_cookie(COOKIE, raw, max_age=s.refresh_token_days * 86400, path=COOKIE_PATH,
                        httponly=True, secure=s.cookie_secure, samesite="strict")  # REQ-20


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


def token_body(access: str) -> dict:
    # o refresh token nunca vai no corpo (REQ-20)
    return {"status": "ok", "access_token": access, "token_type": "bearer",
            "expires_in": get_settings().access_token_minutes * 60}
