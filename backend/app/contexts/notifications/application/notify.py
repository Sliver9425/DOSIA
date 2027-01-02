import logging
from collections.abc import Sequence
from uuid import UUID

from app.contexts.notifications.domain.models import PushMessage
from app.contexts.notifications.domain.ports import PushSenderPort
from app.contexts.notifications.domain.repositories import PushTokenRepository
from app.core.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


class NotifyUsersUseCase:
    """Envía un aviso a todos los dispositivos de unos usuarios. Mejor esfuerzo: nunca lanza."""

    def __init__(
        self, tokens: PushTokenRepository, sender: PushSenderPort, uow: UnitOfWork
    ) -> None:
        self._tokens = tokens
        self._sender = sender
        self._uow = uow

    async def execute(
        self, *, user_ids: Sequence[UUID], title: str, body: str, data: dict[str, str]
    ) -> int:
        """Devuelve cuántos mensajes aceptó el proveedor."""
        registered = await self._tokens.list_for_users(user_ids)
        if not registered:
            return 0
        messages = [
            PushMessage(to=item.token, title=title, body=body, data=data) for item in registered
        ]
        try:
            outcomes = await self._sender.send(messages)
        except Exception:
            logger.exception("The push sender failed")
            return 0
        dead = [outcome.token for outcome in outcomes if outcome.token_is_dead]
        if dead:
            await self._tokens.delete_many(dead)  # el dispositivo ya no existe
            await self._uow.commit()
        return sum(1 for outcome in outcomes if outcome.delivered)