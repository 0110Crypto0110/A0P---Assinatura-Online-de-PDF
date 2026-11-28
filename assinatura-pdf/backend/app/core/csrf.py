"""Proteção contra CSRF por verificação de Origin/Referer (REQ-65).

Requisições que alteram estado precisam vir de uma origem confiável. Sem Origin
nem Referer, só passam as que não carregam cookies (clientes que não são navegadores).
"""
from urllib.parse import urlparse

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.errors import error_body

UNSAFE = {"POST", "PUT", "DELETE", "PATCH"}


def _origin_of(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


class CsrfMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, allowed_origins: list[str]):
        super().__init__(app)
        self.allowed = set(allowed_origins)

    async def dispatch(self, request, call_next):
        if request.method in UNSAFE and request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            referer = request.headers.get("referer")
            if origin:
                ok = origin in self.allowed
            elif referer:
                ok = _origin_of(referer) in self.allowed
            else:
                ok = not request.cookies
            if not ok:
                return JSONResponse(error_body("CSRF_001", "Origem da requisição não permitida."),
                                    status_code=403)
        return await call_next(request)
