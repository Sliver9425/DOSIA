import asyncio
from datetime import datetime


class FixedClock:
    def __init__(self, instant: datetime) -> None:
        self._instant = instant

    def now(self) -> datetime:
        return self._instant


class FakeWebSocket:
    """Doble mínimo de WebSocket: registra lo enviado y cómo se cerró."""

    def __init__(self, *, fail_with: Exception | None = None, delay: float = 0.0) -> None:
        self.sent: list[str] = []
        self.closed: tuple[int, str] | None = None
        self._fail_with = fail_with
        self._delay = delay

    async def send_text(self, data: str) -> None:
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._fail_with is not None:
            raise self._fail_with
        self.sent.append(data)

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        self.closed = (code, reason or "")


class TracingWebSocket(FakeWebSocket):
    """Registra inicio y fin de cada envío para detectar envíos solapados."""

    def __init__(self) -> None:
        super().__init__()
        self.trace: list[str] = []

    async def send_text(self, data: str) -> None:
        self.trace.append("start")
        await asyncio.sleep(0.01)
        self.trace.append("end")
        await super().send_text(data)