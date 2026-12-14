from collections import defaultdict, deque
from datetime import datetime, timedelta

from app.core.clock import Clock

MAX_TRACKED_KEYS = 10_000


class HandshakeRateLimiter:
    """Bloquea temporalmente a quien acumula demasiados handshakes fallidos.

    En memoria y por clave (la IP del cliente): válido con un único proceso.
    """

    def __init__(
        self,
        clock: Clock,
        *,
        max_failures: int = 10,
        window: timedelta = timedelta(seconds=60),
    ) -> None:
        self._clock = clock
        self._max_failures = max_failures
        self._window = window
        self._failures: defaultdict[str, deque[datetime]] = defaultdict(deque)

    def is_blocked(self, key: str) -> bool:
        self._prune(key)
        return len(self._failures.get(key, ())) >= self._max_failures

    def record_failure(self, key: str) -> None:
        if len(self._failures) > MAX_TRACKED_KEYS:
            for tracked in list(self._failures):
                self._prune(tracked)
        self._failures[key].append(self._clock.now())

    def _prune(self, key: str) -> None:
        attempts = self._failures.get(key)
        if attempts is None:
            return
        threshold = self._clock.now() - self._window
        while attempts and attempts[0] <= threshold:
            attempts.popleft()
        if not attempts:
            del self._failures[key]