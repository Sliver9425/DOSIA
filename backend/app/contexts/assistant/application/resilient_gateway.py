import logging
from datetime import datetime, timedelta

from app.contexts.assistant.domain.exceptions import (
    AssistantUnavailableError,
    LLMProviderError,
)
from app.contexts.assistant.domain.models import LLMRequest, LLMResponse
from app.contexts.assistant.domain.ports import LLMProviderPort
from app.core.clock import Clock

logger = logging.getLogger(__name__)


class ResilientLLMGateway:
    """Prueba primero el proveedor principal y conmuta al de reserva si falla.

    Circuit breaker: tras `failure_threshold` fallos seguidos del principal, lo salta durante
    `cooldown` (así no se espera su timeout en cada pregunta) y luego lo prueba de nuevo.
    La respuesta indica qué proveedor contestó (`provider`).
    """

    def __init__(
        self,
        primary: LLMProviderPort,
        fallback: LLMProviderPort,
        clock: Clock,
        *,
        failure_threshold: int = 3,
        cooldown: timedelta = timedelta(seconds=60),
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._clock = clock
        self._failure_threshold = failure_threshold
        self._cooldown = cooldown
        self._consecutive_failures = 0
        self._skip_primary_until: datetime | None = None

    async def complete(self, request: LLMRequest) -> LLMResponse:
        now = self._clock.now()
        if self._primary_allowed(now):
            try:
                response = await self._primary.complete(request)
            except LLMProviderError as exc:
                self._record_failure(now)
                logger.warning(
                    "%s failed (%s): using %s", exc.provider.value, exc.reason, self._fallback.name
                )
            else:
                self._consecutive_failures = 0
                self._skip_primary_until = None
                return response
        else:
            logger.info("%s skipped (circuit open): using %s", self._primary.name, self._fallback.name)

        try:
            return await self._fallback.complete(request)
        except LLMProviderError as exc:
            logger.error("%s failed too (%s): no AI provider available", exc.provider.value, exc.reason)
            raise AssistantUnavailableError("No AI provider is available right now") from exc

    def _primary_allowed(self, now: datetime) -> bool:
        return self._skip_primary_until is None or now >= self._skip_primary_until

    def _record_failure(self, now: datetime) -> None:
        self._consecutive_failures += 1
        if self._consecutive_failures >= self._failure_threshold:
            self._skip_primary_until = now + self._cooldown