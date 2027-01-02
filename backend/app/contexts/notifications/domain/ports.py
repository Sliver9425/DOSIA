from collections.abc import Sequence
from typing import Protocol

from app.contexts.notifications.domain.models import PushMessage, PushOutcome


class PushSenderPort(Protocol):
    async def send(self, messages: Sequence[PushMessage]) -> list[PushOutcome]:
        """Un resultado por mensaje, en el mismo orden. Los fallos de red no lanzan: dan delivered=False."""