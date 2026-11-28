# Mapa de requisitos

Arquivos relativos a `backend/` (ou `frontend/src/` quando indicado). Testes em `tests/`.

| Requisitos | Onde |
|---|---|
| REQ-01, 02 | `app/core/passwords.py` (política e Argon2id 64MB/3/4); validação em `api/v1/auth.py` |
| REQ-03, 04 | `app/services/auth.py` (bloqueio, mensagem única, hash descartável) |
| REQ-05, 53 | `app/core/rate_limit.py`; uso em `api/v1/auth.py` e `api/v1/documents.py` |
| REQ-06 a 10 | `app/services/passkeys.py`, `api/v1/passkeys.py`; UI em `pages/Login.jsx` e `pages/Security.jsx` |
| REQ-11 a 16 | `app/core/totp.py`, `app/services/twofa.py`, `api/v1/account.py`; QR em `pages/Security.jsx` |
| REQ-17 a 20 | `app/core/tokens.py`, `api/v1/common.py` (cookie) |
| REQ-21 a 23 | `app/services/sessions.py` (`logout`), `api/deps.py` (consulta à denylist) |
| REQ-24 a 28 | `app/core/tokens.py` (claims), `api/deps.py` (verificações) |
| REQ-29, 30 | `app/services/sessions.py` (`rotate`) |
| REQ-31 a 36 | `app/main.py` (CORS) |
| REQ-37 a 44 | `app/core/security_headers.py` |
| REQ-45 | `app/services/keys.py`, `app/core/crypto.py` |
| REQ-46 a 49 | `app/pdf/worker.py`, `app/services/documents.py` |
| REQ-50 a 52, 54 | `app/pdf/worker.py` (`verify`), `app/services/documents.py` (`verify_document`) |
| REQ-55, 56 | `app/services/audit.py`, `db/models.py` (`AuditLog`), trigger em `alembic/versions/..._0001_initial.py` |
| REQ-57, 58 | `api/v1/account.py`, `app/services/security.py`; UI em `pages/Security.jsx` |
| REQ-59 | a chave privada só passa pela entrada do worker; nenhum log ou erro a inclui (`services/sandbox.py`) |
| REQ-60, 61 | `app/services/documents.py` (`check_upload`), `api/v1/documents.py` |
| REQ-62, 63 | `app/services/sandbox.py`, `app/pdf/worker.py` |
| REQ-64 | `api/v1/auth.py` (`RegisterIn`); SQL parametrizado pelo SQLAlchemy |
| REQ-65 | `app/core/csrf.py` |
| REQ-66 | `.github/dependabot.yml` (raiz) |
| RNF-01 a 04 | estrutura do repositório; FastAPI; React + Tailwind; PostgreSQL |
| RNF-05 a 08 | `app/core/config.py`, `.env.example`, `.gitignore` |
| RNF-09 a 11 | `alembic/versions/` (todas com `upgrade` e `downgrade`) |
| RNF-12 a 15 | `app/core/errors.py` |
| RNF-16, 17 | `app/main.py` (prefixo `/api/v1`) |

## Testes que cobrem cada área
`test_passwords.py` (REQ-01/02) · `test_auth.py` (REQ-03 a 05, 64) · `test_http.py` (REQ-31 a 44, RNF-12) ·
`test_sessions.py` (REQ-15, 20 a 23, 25, 28 a 30, 65, 2FA) · `test_units.py` (TOTP, contador WebAuthn, REQ-63) ·
`test_pdf.py` (REQ-46, 50 a 52, 60, 63; exige pyHanko instalado).
