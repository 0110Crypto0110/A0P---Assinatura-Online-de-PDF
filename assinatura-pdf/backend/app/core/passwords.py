"""Política e armazenamento de senhas (REQ-01, REQ-02)."""
import re

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

# RFC 9106: memory=64MB, iterations=3, parallelism=4
_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=4)


def check_policy(password: str) -> list[str]:
    """Devolve a lista de regras violadas (vazia = senha aceita)."""
    problems = []
    if len(password) < 12:
        problems.append("mínimo de 12 caracteres")
    if not re.search(r"[A-Z]", password):
        problems.append("pelo menos uma letra maiúscula")
    if not re.search(r"[a-z]", password):
        problems.append("pelo menos uma letra minúscula")
    if not re.search(r"\d", password):
        problems.append("pelo menos um número")
    if not re.search(r"[^A-Za-z0-9]", password):
        problems.append("pelo menos um símbolo")
    return problems


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False
