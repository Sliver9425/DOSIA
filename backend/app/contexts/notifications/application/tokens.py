from uuid import UUID, uuid4

from app.contexts.notifications.domain.models import Platform, PushToken, validate_push_token
from app.contexts.notifications.domain.repositories import PushTokenRepository
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork


class RegisterPushTokenUseCase:
    def __init__(
        self, tokens: PushTokenRepository, uow: UnitOfWork, clock: Clock, *, max_per_user: int = 10
    ) -> None:
        self._tokens = tokens
        self._uow = uow
        self._clock = clock
        self._max_per_user = max_per_user

    async def execute(
        self, *, user_id: UUID, token: str, platform: Platform, device_name: str | None
    ) -> None:
        value = validate_push_token(token)
        now = self._clock.now()
        name = " ".join(device_name.split())[:80] if device_name else ""
        await self._tokens.upsert(
            PushToken(
                id=uuid4(),
                user_id=user_id,
                token=value,
                platform=platform,
                device_name=name or None,
                created_at=now,
                last_seen_at=now,
            )
        )
        await self._tokens.prune(user_id, self._max_per_user)
        await self._uow.commit()


class UnregisterPushTokenUseCase:
    def __init__(self, tokens: PushTokenRepository, uow: UnitOfWork) -> None:
        self._tokens = tokens
        self._uow = uow

    async def execute(self, *, user_id: UUID, token: str) -> None:
        await self._tokens.delete(token.strip(), user_id)
        await self._uow.commit()