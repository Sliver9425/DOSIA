from datetime import UTC, datetime, timedelta

from app.contexts.dispenser_iot.infrastructure.handshake_limiter import HandshakeRateLimiter
from tests.dispenser_iot.fakes import MutableClock

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def test_blocks_after_the_maximum_failures_and_forgets_after_the_window() -> None:
    clock = MutableClock(T0)
    limiter = HandshakeRateLimiter(clock, max_failures=3, window=timedelta(seconds=60))
    assert not limiter.is_blocked("1.2.3.4")

    for _ in range(3):
        limiter.record_failure("1.2.3.4")

    assert limiter.is_blocked("1.2.3.4")
    assert not limiter.is_blocked("5.6.7.8")  # otras IP no se ven afectadas

    clock.instant = T0 + timedelta(seconds=61)
    assert not limiter.is_blocked("1.2.3.4")