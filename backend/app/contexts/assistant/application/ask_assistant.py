import logging
from collections.abc import Sequence

from app.contexts.assistant.application.prompting import (
    DISCLAIMER,
    NO_INFO_TEXT,
    UNAVAILABLE_TEXT,
    ModelOutputError,
    build_messages,
    parse_model_output,
)
from app.contexts.assistant.domain.exceptions import (
    AssistantQuotaExceededError,
    AssistantUnavailableError,
    EmbeddingUnavailableError,
    InvalidQuestionError,
)
from app.contexts.assistant.domain.knowledge import (
    AssistantAnswer,
    RetrievedDocument,
    Severity,
)
from app.contexts.assistant.domain.models import LLMRequest
from app.contexts.assistant.domain.rag_ports import (
    CompletionPort,
    EmbeddingPort,
    InteractionRepository,
)
from app.core.rate_limit import FailureRateLimiter

logger = logging.getLogger(__name__)

MIN_QUESTION_CHARS = 3
MAX_QUESTION_CHARS = 500
MAX_MEDICATIONS = 20
MAX_MEDICATION_CHARS = 80


def _clean_medications(medications: Sequence[str]) -> list[str]:
    cleaned = (" ".join(name.split())[:MAX_MEDICATION_CHARS] for name in medications)
    return [name for name in cleaned if name][:MAX_MEDICATIONS]


def _fixed(text: str, *, danger: bool = False) -> AssistantAnswer:
    return AssistantAnswer(text, danger, "none", False, ())


def _from_sources(sources: Sequence[RetrievedDocument], danger: bool) -> AssistantAnswer:
    """Sin IA utilizable: se muestra el texto de las fichas, que es conocimiento verificado."""
    body = "\n".join(f"- {doc.title}: {doc.content}" for doc in sources)
    text = f"No pude preparar una explicación sencilla. Esto dice la información disponible:\n{body}"
    return AssistantAnswer(f"{text}\n\n{DISCLAIMER}", danger, "none", True, tuple(sources))


class AskAssistantUseCase:
    def __init__(
        self,
        repository: InteractionRepository,
        embedder: EmbeddingPort,
        gateway: CompletionPort,
        limiter: FailureRateLimiter,
        *,
        top_k: int = 4,
        min_similarity: float = 0.55,
    ) -> None:
        self._repository = repository
        self._embedder = embedder
        self._gateway = gateway
        self._limiter = limiter
        self._top_k = top_k
        self._min_similarity = min_similarity

    import logging
from collections.abc import Sequence

from app.contexts.assistant.domain.knowledge import (
    AssistantAnswer,
    RetrievedDocument,
)
from app.contexts.assistant.domain.rag_ports import (
    CompletionPort,
    EmbeddingPort,
    InteractionRepository,
)
from app.core.rate_limit import FailureRateLimiter

logger = logging.getLogger(__name__)

MIN_QUESTION_CHARS = 3
MAX_QUESTION_CHARS = 500
MAX_MEDICATIONS = 20
MAX_MEDICATION_CHARS = 80


def _clean_medications(medications: Sequence[str]) -> list[str]:
    cleaned = (" ".join(name.split())[:MAX_MEDICATION_CHARS] for name in medications)
    return [name for name in cleaned if name][:MAX_MEDICATIONS]


def _fixed(text: str, *, danger: bool = False) -> AssistantAnswer:
    return AssistantAnswer(text, danger, "none", False, ())


def _from_sources(sources: Sequence[RetrievedDocument], danger: bool) -> AssistantAnswer:
    """Sin IA utilizable: se muestra el texto de las fichas, que es conocimiento verificado."""
    body = "\n".join(f"- {doc.title}: {doc.content}" for doc in sources)
    text = f"No pude preparar una explicación sencilla. Esto dice la información disponible:\n{body}"
    return AssistantAnswer(f"{text}\n\n{DISCLAIMER}", danger, "none", True, tuple(sources))


class AskAssistantUseCase:
    def __init__(
        self,
        repository: InteractionRepository,
        embedder: EmbeddingPort,
        gateway: CompletionPort,
        limiter: FailureRateLimiter,
        *,
        top_k: int = 4,
        min_similarity: float = 0.55,
    ) -> None:
        self._repository = repository
        self._embedder = embedder
        self._gateway = gateway
        self._limiter = limiter
        self._top_k = top_k
        self._min_similarity = min_similarity

    async def execute(
        self, user_key: str, question: str, medications: Sequence[str] = ()
    ) -> AssistantAnswer:
        question = " ".join(question.split())
        if not MIN_QUESTION_CHARS <= len(question) <= MAX_QUESTION_CHARS:
            raise InvalidQuestionError(
                f"The question must have between {MIN_QUESTION_CHARS} and {MAX_QUESTION_CHARS} characters"
            )
        meds = _clean_medications(medications)

        if self._limiter.is_blocked(user_key):
            raise AssistantQuotaExceededError("Too many questions, try again later")
        self._limiter.record_failure(user_key)  # se usa como cuota: cada pregunta cuenta

        try:
            vector = await self._embedder.embed_query(" ".join([question, *meds]))
        except EmbeddingUnavailableError as exc:
            logger.warning("Embeddings unavailable: %s", exc)
            return _fixed(UNAVAILABLE_TEXT)

        found = await self._repository.search(vector, limit=self._top_k)
        sources = tuple(doc for doc in found if doc.similarity >= self._min_similarity)
        if not sources:
            return _fixed(NO_INFO_TEXT)
        severe = any(doc.severity is Severity.SEVERE for doc in sources)

        try:
            response = await self._gateway.complete(
                LLMRequest(messages=build_messages(question, meds, sources), temperature=0.1)
            )
        except AssistantUnavailableError:
            return _from_sources(sources, severe)
        try:
            text, model_flag = parse_model_output(response.text)
        except ModelOutputError as exc:
            logger.warning("Unusable model output from %s: %s", response.provider.value, exc)
            return _from_sources(sources, severe)

        # Una fuente grave fuerza la alerta aunque el modelo diga que no
        return AssistantAnswer(
            f"{text}\n\n{DISCLAIMER}", model_flag or severe, response.provider.value, True, sources
        )