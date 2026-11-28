# Assinatura Digital de PDFs

Projeto 3 de Segurança da Informação (UAB00084, UFRPE/UABJ). Sistema web em que usuários autenticados
assinam PDFs com um selo visual e qualquer pessoa verifica a autenticidade de um documento.

- `backend/`: API REST em FastAPI (Python)
- `frontend/`: React + Vite + Tailwind CSS
- `docs/`: [Arquitetura](docs/ARQUITETURA.md) · [Mapa de requisitos](docs/REQUISITOS.md)

> **Estado:** o código foi escrito sem poder executá-lo. Siga os passos abaixo, rode os testes
> e leia `backend/ROADMAP.md` (pendências conhecidas) antes de confiar em qualquer parte.

## Pré-requisitos
- Python 3.11 ou mais novo
- Node.js 20 ou mais novo
- PostgreSQL 16 (o `docker-compose.yml` sobe um, se você tiver Docker)

## Passo a passo

### 1. Banco de dados
```bash
docker compose up -d db
```
Sem Docker, crie manualmente um banco e um usuário e ajuste o `DATABASE_URL` do passo 2.

### 2. Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/generate_keys.py    # cria keys/jwt_private.pem e keys/jwt_public.pem
cp .env.example .env               # Windows: copy .env.example .env
```
Edite o `.env`:
- `DATABASE_URL=postgresql+psycopg://assinatura:assinatura_dev@localhost:5432/assinatura` (valores do compose)
- `MASTER_KEY=` com a saída de `python -c "import secrets; print(secrets.token_urlsafe(48))"`

Depois:
```bash
alembic upgrade head               # cria as tabelas
pytest                             # testes (usam SQLite em memória, não precisam do PostgreSQL)
uvicorn app.main:app --reload      # API em http://localhost:8000
```
Conferência: `http://localhost:8000/api/v1/health` deve responder `{"status":"ok"}`.
Em desenvolvimento, a documentação interativa fica em `http://localhost:8000/api/v1/docs`.

### 3. Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev                        # http://localhost:5173
```

### 4. Roteiro de teste manual
1. Abra `http://localhost:5173/#register` e crie uma conta (senha com 12+ caracteres, maiúscula, minúscula, número e símbolo).
2. Entre, vá em **Segurança**, ative o 2FA (QR Code no Google Authenticator) e **guarde os códigos de recuperação**.
3. Adicione uma passkey. Saia e entre com ela.
4. Em **Assinar**, envie um PDF, clique para posicionar o selo e baixe o resultado.
5. Abra o PDF assinado no Adobe Reader ou no Okular e confira a assinatura.
6. Em **Verificar** (não precisa de login), envie o PDF assinado: deve dar "Documento íntegro".
   Edite o PDF (qualquer byte) e envie de novo: "Documento adulterado". Envie um PDF sem assinatura: "Assinatura não encontrada".

## Problemas comuns
| Sintoma | Causa e solução |
|---|---|
| O backend não sobe e mostra `ValidationError` | Falta alguma variável obrigatória no `.env` (RNF-08), ou `MASTER_KEY` tem menos de 32 caracteres |
| Erro de CORS no navegador | `CORS_ORIGINS` precisa ser exatamente a origem do frontend, com porta e sem barra final |
| Login funciona, mas o refresh falha no Safari | O cookie é `Secure` e o Safari não o aceita em `http://localhost`. Use `COOKIE_SECURE=false` só em desenvolvimento, ou outro navegador |
| `403 CSRF_001` | A requisição veio de uma origem fora de `CORS_ORIGINS` (ou sem Origin, mas com cookie) |
| `429 RATE_001` | Limite de tentativas. Aguarde um minuto |
| `DOC_500` ao assinar | Falha no worker do PDF. Rode `python -m app.pdf.worker < /dev/null` para ver se o pyHanko importa, e veja `pip show pyhanko` |
| Passkey não funciona | `RP_ID` precisa ser o domínio sem porta (`localhost`) e o frontend deve estar em uma das `CORS_ORIGINS` |
| `alembic` não acha o módulo `app` | Rode os comandos dentro de `backend/` |

## Entrega
A especificação exige **dois repositórios privados** (backend e frontend), cada um com GitHub Project,
`@ygoramaral` como colaborador, uma issue por requisito (`REQ-01 Política de senhas`), uma branch por issue
e `Ref #<id>` no fim de cada commit. Este repositório único serve para desenvolver: antes de entregar,
copie `backend/` e `frontend/` (cada um já tem README e `.gitignore`) para repositórios separados.
Lembre de informar os repositórios ao professor e de que a entrega é a branch `main`.
