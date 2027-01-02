from collections.abc import Sequence
from dataclasses import replace
from uuid import UUID

from app.contexts.notifications.domain.models import PushMessage, PushOutcome, PushToken


class InMemoryPushTokenRepository:
    def __init__(self) -> None:
        self.items: dict[str, PushToken] = {}

    async def upsert(self, token: PushToken) -> None:
        existing = self.items.get(token.token)
        if existing is not None:
            token = replace(
                existing,
                user_id=token.user_id,
                platform=token.platform,
                device_name=token.device_name,
                last_seen_at=token.last_seen_at,
            )
        self.items[token.token] = token

    async def list_for_users(self, user_ids: Sequence[UUID]) -> list[PushToken]:
        return [item for item in self.items.values() if item.user_id in user_ids]

    async def delete(self, token: str, user_id: UUID) -> None:
        existing = self.items.get(token)
        if existing is not None and existing.user_id == user_id:
            del self.items[token]

    async def delete_many(self, tokens: Sequence[str]) -> None:
        for token in tokens:
            self.items.pop(token, None)

    async def prune(self, user_id: UUID, keep: int) -> None:
        mine = sorted(
            (item for item in self.items.values() if item.user_id == user_id),
            key=lambda item: item.last_seen_at,
            reverse=True,
        )
        for stale in mine[keep:]:
            del self.items[stale.token]


class FakePushSender:
    def __init__(
        self,
        *,
        dead: set[str] | None = None,
        deliver: bool = True,
        error: Exception | None = None,
    ) -> None:
        self.sent: list[PushMessage] = []
        self.dead = dead or set()
        self.deliver = deliver
        self.error = error

    async def send(self, messages: Sequence[PushMessage]) -> list[PushOutcome]:
        if self.error is not None:
            raise self.error
        self.sent.extend(messages)
        return [
            PushOutcome(
                message.to,
                delivered=self.deliver and message.to not in self.dead,
                token_is_dead=message.to in self.dead,
            )
            for message in messages
        ]