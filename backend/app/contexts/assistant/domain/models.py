from dataclasses import dataclass
from enum import StrEnum


class ProviderName(StrEnum):
    GROQ = "groq"
    OLLAMA = "ollama"


class ChatRole(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: ChatRole
    content: str
    images: tuple[bytes, ...] = ()


@dataclass(frozen=True, slots=True)
class LLMRequest:
    messages: tuple[ChatMessage, ...]
    json_mode: bool = True  # pide una respuesta JSON válida
    temperature: float = 0.2  # bajo: es un asistente de salud, no creativo
    max_tokens: int = 1200

    def __post_init__(self) -> None:
        from app.contexts.assistant.domain.exceptions import InvalidLLMRequestError

        if not self.messages:
            raise InvalidLLMRequestError("A request needs at least one message")


@dataclass(frozen=True, slots=True)
class LLMResponse:
    text: str
    provider: ProviderName  # quién respondió realmente
    model: str