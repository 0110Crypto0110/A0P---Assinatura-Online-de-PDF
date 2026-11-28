"""Rate limiting por janela deslizante, em memória (REQ-05, REQ-53).

Limitação: o estado vive no processo. Com vários workers ou instâncias, troque
por Redis ou por uma tabela no PostgreSQL. Documente isso no README.
"""
import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60):
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> bool:
        """Registra uma tentativa. Devolve False se passou do limite."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


login_ip_limiter = RateLimiter(10)       # no máximo 10 tentativas por minuto por IP
login_account_limiter = RateLimiter(10)  # e por conta
totp_limiter = RateLimiter(5)            # códigos TOTP por usuário
passkey_ip_limiter = RateLimiter(20)
verify_ip_limiter = RateLimiter(20)      # REQ-53
sign_user_limiter = RateLimiter(20)

_ALL = [login_ip_limiter, login_account_limiter, totp_limiter,
        passkey_ip_limiter, verify_ip_limiter, sign_user_limiter]


def reset_all() -> None:
    for limiter in _ALL:
        limiter.reset()
