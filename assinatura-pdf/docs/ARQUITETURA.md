# Arquitetura

```
Navegador (React)  ──HTTPS──▶  API FastAPI  ──▶  PostgreSQL
                                   │
                                   └─▶ worker isolado (parsing, assinatura e verificação do PDF)
```
O PDF atravessa a API e volta ao usuário. O banco guarda só hashes e metadados (LGPD, seção 9.2).

## Backend (`backend/app`)
| Camada | Pasta | Responsabilidade |
|---|---|---|
| Entrada | `main.py`, `core/csrf.py`, `core/security_headers.py` | Cadeia de middlewares: CORS, cabeçalhos de segurança, CSRF. Valem para toda requisição, num lugar só |
| Rotas | `api/v1/*.py`, `api/deps.py` | Validam a entrada e chamam serviços. `deps.get_auth` confere o JWT (assinatura, denylist, sessão, `iat`, User-Agent, IP) |
| Serviços | `services/` | Regras: `auth`, `sessions` (tokens e rotação), `twofa`, `passkeys`, `documents`, `audit`, `security`, `keys`, `sandbox` |
| Infra | `core/` | `config` (variáveis do `.env`), `passwords` (Argon2id), `tokens` (JWT), `totp`, `crypto`, `rate_limit`, `errors` |
| Worker | `pdf/worker.py` | Roda em processo separado, sem acesso às variáveis do servidor |
| Dados | `db/models.py`, `alembic/` | Modelos e migrations versionadas (`0001` inicial, `0002` chaves, atividade e WebAuthn) |

Convenções: todas as rotas ficam em `/api/v1`; erros seguem `{code, message, timestamp}` com códigos por
domínio (`AUTH_`, `DOC_`, `VAL_`, `RATE_`, `CSRF_`, `GEN_`); nenhum segredo no código, tudo vem do `.env`.

## Fluxos principais
**Login com senha:** limite de tentativas (IP e conta) → senha (Argon2id, bloqueio após 5 falhas, erro único) →
se houver 2FA, devolve um `challenge` curto (que não serve como access token) → após o código TOTP,
emite access token (15 min, no corpo) e refresh token (7 dias, só em cookie HttpOnly).

**Refresh:** o cookie chega a `/auth/refresh`; o token é de uso único. O servidor invalida o antigo e emite
um par novo. Se um token já usado reaparecer, todas as sessões do usuário são encerradas.

**Assinatura:** upload → tamanho e magic number → worker (rejeita JavaScript, assina com a chave do usuário
via pyHanko, embute a assinatura no PDF) → grava hashes, posição e IP → devolve o PDF e descarta o arquivo.

**Verificação:** upload → worker confere a assinatura embutida e se nada foi acrescentado depois →
compara o hash do arquivo com o registrado → "íntegro", "adulterado" ou "assinatura não encontrada".

## Decisões e limites
- Access token só em memória no frontend; o refresh vive no cookie e nunca aparece no corpo das respostas.
- Chaves privadas e segredos TOTP ficam criptografados (Fernet, chave derivada de `MASTER_KEY`).
  Em produção, a chave privada deveria ficar num HSM (REQ-45).
- Certificados autoassinados: a verificação prova integridade e vínculo com o registro, não uma cadeia pública de confiança.
- Rate limit em memória: com mais de um processo, trocar por Redis.
- Atrás de proxy, configure o uvicorn (`--proxy-headers`) para que o IP do cliente seja o real.
