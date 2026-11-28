"""Configuração via variáveis de ambiente (RNF-05, RNF-08).

Campos sem valor padrão são obrigatórios: se faltar algum, o pydantic levanta
ValidationError na criação do Settings e a aplicação não sobe.
"""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "production"
    database_url: str

    jwt_algorithm: str
    jwt_private_key_path: str
    jwt_public_key_path: str
    access_token_minutes: int = 15   # REQ-18
    refresh_token_days: int = 7      # REQ-19

    master_key: str

    cors_origins: str                # lista separada por vírgula
    rp_id: str                       # REQ-09
    rp_name: str

    cookie_secure: bool = True       # em dev com http, só Safari reclama de Secure
    sandbox_timeout_seconds: int = 30
    max_upload_bytes: int = 20 * 1024 * 1024  # REQ-61

    @field_validator("jwt_algorithm")
    @classmethod
    def _alg(cls, v: str) -> str:
        if v not in {"RS256", "ES256"}:  # REQ-17: nunca "none", nunca HS*
            raise ValueError("JWT_ALGORITHM deve ser RS256 ou ES256")
        return v

    @field_validator("master_key")
    @classmethod
    def _master(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("MASTER_KEY deve ter pelo menos 32 caracteres")
        return v

    @field_validator("cors_origins")
    @classmethod
    def _cors(cls, v: str) -> str:
        origins = [o.strip() for o in v.split(",") if o.strip()]
        if not origins or "*" in origins:  # REQ-31
            raise ValueError("CORS_ORIGINS deve listar origens explícitas, sem '*'")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_dev(self) -> bool:
        return self.environment == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
