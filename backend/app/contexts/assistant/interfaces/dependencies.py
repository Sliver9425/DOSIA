from datetime import timedelta
from functools import lru_cache

from app.contexts.assistant.application.resilient_gateway import ResilientLLMGateway
from app.contexts.assistant.infrastructure.groq_adapter import GroqLLMAdapter
from app.contexts.assistant.infrastructure.ollama_adapter import OllamaLLMAdapter
from app.core.clock import SystemClock
from app.core.config import get_settings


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