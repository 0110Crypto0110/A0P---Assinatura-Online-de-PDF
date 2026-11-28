# Estado por requisito

Código escrito, mas **ainda não executado**: rode `pytest` e corrija o que aparecer.
As partes que mais merecem atenção estão marcadas com ⚠.

| Fase | Entrega | Requisitos | Estado |
|------|---------|-----------|--------|
| 0 | Config, erros, headers, CORS, Argon2id | RNF-05..08, 12..16, REQ-01, 02, 31..44 | escrito |
| 1 | Migrations 0001 e 0002 (todas as tabelas, trigger append-only) | RNF-04, 09..11, REQ-55 | escrito |
| 2 | Cadastro, login, bloqueio, erro único, rate limit | REQ-03, 04, 05, 64 | escrito |
| 3 | JWT ES256, refresh opaco em cookie, denylist, rotação, reuso | REQ-17..30 | escrito |
| 4 | CSRF por Origin/Referer, checagens do payload | REQ-24..28, 65 | escrito |
| 5 | TOTP, QR (no frontend), códigos de recuperação, alerta | REQ-11..16 | escrito |
| 6 | Passkeys ⚠ (biblioteca `webauthn`) | REQ-06..10 | escrito |
| 7 | Chaves por usuário, assinatura PDF ⚠ (biblioteca `pyhanko`) | REQ-45..49 | escrito |
| 8 | Verificação pública | REQ-50..54 | escrito |
| 9 | Auditoria, sessões ativas, atividade de segurança | REQ-55..59 | escrito |
| 10 | Upload (magic number, 20 MB, JS) e worker isolado | REQ-60..64 | escrito |
| 11 | Frontend React + Vite + Tailwind | RNF-01..03 | escrito |
| 12 | Dependabot | REQ-66 | escrito |

## Pendências conhecidas
- ⚠ As chamadas ao pyHanko (`app/pdf/worker.py`) e ao py_webauthn (`app/services/passkeys.py`) foram escritas
  de memória, sem poder instalar as bibliotecas. Se a API de alguma versão for diferente, o erro aparece ali.
- Teste manual obrigatório: abrir o PDF assinado no Adobe Reader ou no Okular e conferir o selo e a assinatura.
- Rate limit em memória do processo: com vários workers, trocar por Redis ou tabela.
- Detecção de JavaScript (REQ-63): cobre `/JS` e `/JavaScript` em texto e em streams Flate. Nomes ofuscados
  (`/J#53`) escapam. Para endurecer, percorra os objetos com um parser.
- REQ-62: o worker roda como processo filho com limites e sem as variáveis do servidor. Para produção,
  rode-o também num container com `--network none`.
- REQ-45: certificados autoassinados. A verificação confere integridade e vínculo com o registro no banco,
  não uma cadeia de confiança pública.
- O selo mostra o nome sem acentos (fonte padrão do PDF). O certificado guarda o nome completo.
- Fora do escopo feito: `X-Request-ID` não é gerado; HSTS só vale atrás de HTTPS; docs do FastAPI só em dev.
