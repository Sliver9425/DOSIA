from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.notifications.application.notify import NotifyUsersUseCase
from app.contexts.notifications.application.tokens import (
    RegisterPushTokenUseCase,
    UnregisterPushTokenUseCase,
)
from app.contexts.notifications.domain.ports import PushSenderPort
from app.contexts.notifications.infrastructure.expo_sender import DisabledPushSender, ExpoPushSender
from app.contexts.notifications.infrastructure.repositories import SqlAlchemyPushTokenRepository
from app.core.config import get_settings
from app.core.database import SqlAlchemyUnitOfWork
from app.core.deps import ClockDep, SessionDep


@lru_cache
def get_push_sender() -> PushSenderPort:
    settings = get_settings()
    if not settings.push_enabled:
        return DisabledPushSender()
    return ExpoPushSender(
        access_token=settings.expo_access_token, timeout=settings.push_timeout_seconds
    )


def build_notify_users(session: AsyncSession) -> NotifyUsersUseCase:
    return NotifyUsersUseCase(
        SqlAlchemyPushTokenRepository(session), get_push_sender(), SqlAlchemyUnitOfWork(session)
    )


@dataclass(frozen=True, slots=True)
class PushTokenUseCases:
    register: RegisterPushTokenUseCase
    unregister: UnregisterPushTokenUseCase


def get_push_token_use_cases(session: SessionDep, clock: ClockDep) -> PushTokenUseCases:
    tokens = SqlAlchemyPushTokenRepository(session)
    uow = SqlAlchemyUnitOfWork(session)
    return PushTokenUseCases(
        register=RegisterPushTokenUseCase(
            tokens, uow, clock, max_per_user=get_settings().push_max_tokens_per_user
        ),
        unregister=UnregisterPushTokenUseCase(tokens, uow),
    )