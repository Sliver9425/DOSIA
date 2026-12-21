from datetime import timedelta
from functools import lru_cache

from app.contexts.assistant.application.ask_assistant import AskAssistantUseCase
from app.contexts.assistant.application.resilient_gateway import ResilientLLMGateway
from app.contexts.assistant.infrastructure.groq_adapter import GroqLLMAdapter
from app.contexts.assistant.infrastructure.ollama_adapter import OllamaLLMAdapter
from app.contexts.assistant.infrastructure.ollama_embeddings import OllamaEmbeddingAdapter
from app.contexts.assistant.infrastructure.repositories import SqlAlchemyInteractionRepository
from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.deps import SessionDep
from app.core.rate_limit import FailureRateLimiter


def build_groq_adapter() -> GroqLLMAdapter:
    settings = get_settings()
    return GroqLLMAdapter(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        base_url=settings.groq_base_url,
        timeout=settings.groq_timeout_seconds,
        reasoning_effort=settings.groq_reasoning_effort or None,
    )


def build_ollama_adapter() -> OllamaLLMAdapter:
    settings = get_settings()
    return OllamaLLMAdapter(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        timeout=settings.ollama_timeout_seconds,
    )


@lru_cache
def get_llm_gateway() -> ResilientLLMGateway:
    """Una instancia por proceso: guarda el estado del circuit breaker."""
    settings = get_settings()
    return ResilientLLMGateway(
        build_groq_adapter(),
        build_ollama_adapter(),
        SystemClock(),
        failure_threshold=settings.llm_circuit_failures,
        cooldown=timedelta(seconds=settings.llm_circuit_cooldown_seconds),
    )


def build_embedder() -> OllamaEmbeddingAdapter:
    settings = get_settings()
    return OllamaEmbeddingAdapter(
        model=settings.embedding_model,
        base_url=settings.ollama_base_url,
        timeout=settings.embedding_timeout_seconds,
    )


@lru_cache
def get_assistant_limiter() -> FailureRateLimiter:
    """Cuota de preguntas por usuario. En memoria: un solo proceso."""
    return FailureRateLimiter(
        SystemClock(),
        max_failures=get_settings().assistant_questions_per_hour,
        window=timedelta(hours=1),
    )


def get_ask_use_case(session: SessionDep) -> AskAssistantUseCase:
    settings = get_settings()
    return AskAssistantUseCase(
        SqlAlchemyInteractionRepository(session),
        build_embedder(),
        get_llm_gateway(),
        get_assistant_limiter(),
        top_k=settings.rag_top_k,
        min_similarity=settings.rag_min_similarity,
    )


def build_groq_vision_adapter() -> GroqLLMAdapter:
    settings = get_settings()
    return GroqLLMAdapter(
        api_key=settings.groq_api_key,
        model=settings.groq_vision_model,
        base_url=settings.groq_base_url,
        timeout=settings.groq_vision_timeout_seconds,
        reasoning_effort=None,
    )


def build_ollama_vision_adapter() -> OllamaLLMAdapter:
    settings = get_settings()
    return OllamaLLMAdapter(
        model=settings.ollama_vision_model,
        base_url=settings.ollama_base_url,
        timeout=settings.ollama_vision_timeout_seconds,
    )


@lru_cache
def get_vision_gateway() -> ResilientLLMGateway:
    """Gateway para modelos con visión: otra instancia, con su propio circuit breaker."""
    settings = get_settings()
    return ResilientLLMGateway(
        build_groq_vision_adapter(),
        build_ollama_vision_adapter(),
        SystemClock(),
        failure_threshold=settings.llm_circuit_failures,
        cooldown=timedelta(seconds=settings.llm_circuit_cooldown_seconds),
    )