"""Executa o parsing e a assinatura do PDF num processo separado (REQ-62).

O worker não recebe o ambiente do servidor (sem DATABASE_URL, sem MASTER_KEY),
roda com limites de memória, CPU e arquivos, e tem tempo máximo. Em produção, rode
este processo também num container sem rede (docker run --network none).
"""
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError

BACKEND_DIR = Path(__file__).resolve().parents[2]

_ERRORS = {
    "PDF_JS": ("DOC_004", "O PDF contém JavaScript e foi rejeitado.", 400),   # REQ-63
    "PDF_INVALID": ("DOC_005", "PDF inválido, protegido por senha ou não suportado.", 400),
    "PDF_PAGE": ("DOC_006", "A página escolhida não existe no documento.", 400),
}


def _limits() -> None:  # roda no processo filho, só em POSIX
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (25, 25))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    os.setsid()


def run(op: str, header: dict, pdf: bytes) -> bytes:
    head = json.dumps({**header, "op": op}).encode()
    payload = struct.pack(">I", len(head)) + head + pdf
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(BACKEND_DIR)}
    if "SYSTEMROOT" in os.environ:  # Windows
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    kwargs = {"preexec_fn": _limits} if os.name == "posix" else {}
    try:
        proc = subprocess.run([sys.executable, "-m", "app.pdf.worker"], input=payload,
                              capture_output=True, cwd=BACKEND_DIR, env=env,
                              timeout=get_settings().sandbox_timeout_seconds, **kwargs)
    except subprocess.TimeoutExpired:
        raise AppError("DOC_500", "Falha ao processar o documento.", 500)

    if proc.returncode == 0:
        return proc.stdout
    try:
        code = json.loads(proc.stdout.decode())["error"]
    except Exception:
        code = ""
    # nunca repassa stderr: pode ter detalhes internos (REQ-59, RNF-14)
    if code in _ERRORS:
        c, m, st = _ERRORS[code]
        raise AppError(c, m, st)
    raise AppError("DOC_500", "Falha ao processar o documento.", 500)
