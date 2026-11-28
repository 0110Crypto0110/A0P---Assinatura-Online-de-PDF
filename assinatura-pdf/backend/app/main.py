from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import get_settings
from app.core.csrf import CsrfMiddleware
from app.core.errors import register_error_handlers
from app.core.security_headers import SecurityHeadersMiddleware


def create_app() -> FastAPI:
    settings = get_settings()  # falha aqui se faltar variável (RNF-08)

    # Docs interativos carregam scripts externos e conflitam com o CSP (REQ-37).
    app = FastAPI(
        title="Assinatura Digital de PDFs",
        docs_url="/api/v1/docs" if settings.is_dev else None,
        redoc_url=None,
        openapi_url="/api/v1/openapi.json" if settings.is_dev else None,
    )

    # Ordem: o último adicionado é o mais externo. CORS fica por fora para
    # responder preflight antes de qualquer outra coisa.
    app.add_middleware(CsrfMiddleware, allowed_origins=settings.cors_origin_list)  # REQ-65
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,                              # REQ-31
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],            # REQ-32
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],      # REQ-33
        allow_credentials=True,                                               # REQ-34
        expose_headers=["X-Signature-Id", "Content-Disposition"],
        max_age=600,                                                          # REQ-36
    )

    register_error_handlers(app)
    app.include_router(v1_router, prefix="/api/v1")                           # RNF-16
    return app


app = create_app()
