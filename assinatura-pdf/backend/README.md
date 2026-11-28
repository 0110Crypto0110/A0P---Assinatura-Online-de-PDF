# Backend: Assinatura Digital de PDFs

API REST (FastAPI) do Projeto 3 de Segurança da Informação.

## Arquitetura
Segue a sugestão da seção 12 da especificação:

- `app/core/`: infraestrutura transversal (config, erros, cabeçalhos, criptografia de senha)
- `app/main.py`: monta a cadeia de middlewares (CORS, headers, e depois rate limit, CSRF, JWT)
- `app/api/v1/`: rotas sob `/api/v1`, só validam entrada e chamam serviços
- `app/services/`: regras de negócio (auth, sessões, assinatura, verificação, auditoria)
- `app/pdf/`: worker isolado que valida, assina e verifica PDFs (REQ-62)
- `app/db/`: modelos SQLAlchemy e sessão
- `alembic/`: migrações versionadas (RNF-09 a RNF-11)

## Executar
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/generate_keys.py   # par ES256 do JWT
cp .env.example .env   # preencha os valores
uvicorn app.main:app --reload
alembic upgrade head   # cria o schema no PostgreSQL
pytest
```

Veja `../README.md` (passo a passo completo e problemas comuns), `../docs/ARQUITETURA.md` e `../docs/REQUISITOS.md`.
