import hashlib
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

EMBEDDING_DIMENSIONS = 768  # nomic-embed-text; debe coincidir con la columna vector(768)


class Severity(StrEnum):
    SEVERE = "severe"
    MODERATE = "moderate"
    MINOR = "minor"


@dataclass(frozen=True, slots=True)
class InteractionDocument:
    title: str
    content: str
    drugs: tuple[str, ...]
    severity: Severity
    source: str

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(f"{self.title}\n{self.content}".encode()).hexdigest()

    @property
    def embedding_text(self) -> str:
        return f"{self.title}. {self.content}"


@dataclass(frozen=True, slots=True)
class RetrievedDocument:
    id: UUID
    title: str
    content: str
    severity: Severity
    source: str
    similarity: float  # 1 = idéntico (coseno)


@dataclass(frozen=True, slots=True)
class AssistantAnswer:
    answer_text: str
    is_danger_alert: bool
    provider_used: str  # "groq", "ollama" o "none" (respuesta fija o construida con las fichas)
    grounded: bool  # True si se apoya en fichas de la base de conocimiento
    sources: tuple[RetrievedDocument, ...]