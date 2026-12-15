from app.contexts.assistant.domain.models import ProviderName
from app.core.errors import DomainError


class InvalidLLMRequestError(DomainError):
    """La petición al modelo no es válida."""


class LLMProviderError(DomainError):
    """Un proveedor de IA falló. El gateway reacciona conmutando al siguiente."""

    def __init__(self, provider: ProviderName, reason: str) -> None:
        super().__init__(f"{provider.value}: {reason}")
        self.provider = provider
        self.reason = reason


class LLMUnavailableError(LLMProviderError):
    """Red, timeout, límite de cuota, error del servidor o credenciales/modelo inválidos."""


class LLMBadResponseError(LLMProviderError):
    """El proveedor respondió, pero sin un texto utilizable."""


class AssistantUnavailableError(DomainError):
    """Ningún proveedor de IA pudo responder."""


class EmbeddingUnavailableError(DomainError):
    """El servicio de embeddings no pudo responder."""


class InvalidQuestionError(DomainError):
    """La pregunta está vacía o es demasiado larga."""


class AssistantQuotaExceededError(DomainError):
    """El usuario superó el máximo de preguntas por hora."""