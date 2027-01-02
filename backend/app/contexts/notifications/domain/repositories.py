from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from app.contexts.notifications.domain.models import PushToken


class PushTokenRepository(Protocol):
    async def upsert(self, token: PushToken) -> None:
        """Si el token ya existe, pasa al usuario indicado (se actualizan usuario, plataforma y último uso)."""

    async def list_for_users(self, user_ids: Sequence[UUID]) -> list[PushToken]: ...

    async def delete(self, token: str, user_id: UUID) -> None:
        """Solo borra si el token es de ese usuario. Idempotente."""

    async def delete_many(self, tokens: Sequence[str]) -> None: ...

    async def prune(self, user_id: UUID, keep: int) -> None:
        """Conserva los `keep` tokens más recientes del usuario."""