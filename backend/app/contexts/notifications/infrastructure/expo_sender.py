import logging
from collections.abc import Sequence
from typing import Any

import httpx

from app.contexts.notifications.domain.models import PushMessage, PushOutcome

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
BATCH_SIZE = 100  # límite de Expo por petición
TTL_SECONDS = 86_400  # si el teléfono está apagado, el aviso caduca a las 24 h


class ExpoPushSender:
    def __init__(
        self,
        *,
        access_token: str = "",
        timeout: float = 10.0,
        url: str = EXPO_PUSH_URL,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._access_token = access_token
        self._url = url
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def send(self, messages: Sequence[PushMessage]) -> list[PushOutcome]:
        outcomes: list[PushOutcome] = []
        for start in range(0, len(messages), BATCH_SIZE):
            outcomes.extend(await self._send_batch(messages[start : start + BATCH_SIZE]))
        return outcomes

    async def _send_batch(self, batch: Sequence[PushMessage]) -> list[PushOutcome]:
        failed = [PushOutcome(message.to, delivered=False) for message in batch]
        payload = [
            {
                "to": message.to,
                "title": message.title,
                "body": message.body,
                "data": message.data,
                "sound": "default",
                "priority": "high",
                "ttl": TTL_SECONDS,
            }
            for message in batch
        ]
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"
        try:
            response = await self._client.post(self._url, json=payload, headers=headers)
            response.raise_for_status()
            tickets = response.json()["data"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            logger.warning("The Expo push request failed for a batch of %d messages", len(batch))
            return failed
        if not isinstance(tickets, list) or len(tickets) != len(batch):
            logger.warning("Expo returned an unexpected number of tickets")
            return failed
        return [
            self._outcome(message.to, ticket)
            for message, ticket in zip(batch, tickets, strict=True)
        ]

    @staticmethod
    def _outcome(token: str, ticket: Any) -> PushOutcome:
        if not isinstance(ticket, dict):
            return PushOutcome(token, delivered=False)
        if ticket.get("status") == "ok":
            return PushOutcome(token, delivered=True)
        details = ticket.get("details")
        dead = isinstance(details, dict) and details.get("error") == "DeviceNotRegistered"
        return PushOutcome(token, delivered=False, token_is_dead=dead)


class DisabledPushSender:
    """Con PUSH_ENABLED=false: no se envía nada."""

    async def send(self, messages: Sequence[PushMessage]) -> list[PushOutcome]:
        return [PushOutcome(message.to, delivered=False) for message in messages]