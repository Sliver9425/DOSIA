from typing import Protocol

from app.contexts.assistant.domain.models import LLMRequest, LLMResponse, ProviderName


class LLMProviderPort(Protocol):
    """Cualquier proveedor de IA. Lanza LLMProviderError (o subclases) si no puede responder."""

    @property
    def name(self) -> ProviderName: ...

    async def complete(self, request: LLMRequest) -> LLMResponse: ...