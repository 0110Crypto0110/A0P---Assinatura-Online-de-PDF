"""Erros padronizados da API (RNF-12 a RNF-15)."""
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Erro de domínio. Códigos por domínio: AUTH_001, DOC_001, VAL_001 (RNF-13)."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code


def _body(code: str, message: str, **extra) -> dict:
    return {
        "code": code,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **extra,
    }


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(_body(exc.code, exc.message), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        # RNF-14: só campo e motivo, sem stack trace nem detalhes internos.
        fields = [
            {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "reason": e["msg"].removeprefix("Value error, ")}
            for e in exc.errors()
        ]
        return JSONResponse(
            _body("VAL_001", "Dados inválidos.", fields=fields), status_code=400
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        codes = {401: "AUTH_401", 403: "AUTH_403", 404: "GEN_404"}
        return JSONResponse(
            _body(codes.get(exc.status_code, f"GEN_{exc.status_code}"), str(exc.detail)),
            status_code=exc.status_code,
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, __: Exception):
        return JSONResponse(
            _body("GEN_500", "Erro interno do servidor."), status_code=500
        )


error_body = _body
