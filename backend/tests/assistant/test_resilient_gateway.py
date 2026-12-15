from datetime import UTC, datetime, timedelta

import pytest

from app.contexts.assistant.application.resilient_gateway import ResilientLLMGateway
from app.contexts.assistant.domain.exceptions import (
    AssistantUnavailableError,
    InvalidLLMRequestError,
    LLMBadResponseError,
    LLMProviderError,
    LLMUnavailableError,
)
from app.contexts.assistant.domain.models import (
    ChatMessage,
    ChatRole,
    LLMRequest,
    LLMResponse,
    ProviderName,
)
from tests.dispenser_iot.fakes import MutableClock

T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
REQUEST = LLMRequest(messages=(ChatMessage(ChatRole.USER, "hola"),))


class FakeProvider:
    def __init__(self, name: ProviderName, error: LLMProviderError | None = None) -> None:
        self._name = name
        self.error = error
        self.calls = 0

    @property
    def name(self) -> ProviderName:
        return self._name

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return LLMResponse(text="ok", provider=self._name, model="fake")


def make_gateway() -> tuple[ResilientLLMGateway, FakeProvider, FakeProvider, MutableClock]:
    primary, fallback = FakeProvider(ProviderName.GROQ), FakeProvider(ProviderName.OLLAMA)
    clock = MutableClock(T0)
    gateway = ResilientLLMGateway(
        primary, fallback, clock, failure_threshold=3, cooldown=timedelta(seconds=60)
    )
    return gateway, primary, fallback, clock


async def test_the_primary_provider_answers_when_it_works() -> None:
    gateway, primary, fallback, _ = make_gateway()
    response = await gateway.complete(REQUEST)
    assert response.provider is ProviderName.GROQ
    assert (primary.calls, fallback.calls) == (1, 0)


async def test_any_provider_error_switches_to_the_fallback_and_reports_who_answered() -> None:
    for error in (
        LLMUnavailableError(ProviderName.GROQ, "timeout"),
        LLMUnavailableError(ProviderName.GROQ, "rate_limited"),
        LLMBadResponseError(ProviderName.GROQ, "empty_content"),
    ):
        gateway, primary, fallback, _ = make_gateway()
        primary.error = error
        response = await gateway.complete(REQUEST)
        assert response.provider is ProviderName.OLLAMA
        assert (primary.calls, fallback.calls) == (1, 1)


async def test_when_both_providers_fail_the_assistant_is_unavailable() -> None:
    gateway, primary, fallback, _ = make_gateway()
    primary.error = LLMUnavailableError(ProviderName.GROQ, "timeout")
    fallback.error = LLMUnavailableError(ProviderName.OLLAMA, "network_error:ConnectError")
    with pytest.raises(AssistantUnavailableError):
        await gateway.complete(REQUEST)


async def test_the_circuit_breaker_skips_a_failing_primary_and_probes_it_again_later() -> None:
    gateway, primary, fallback, clock = make_gateway()
    primary.error = LLMUnavailableError(ProviderName.GROQ, "timeout")

    for _ in range(3):  # tres fallos seguidos abren el circuito
        await gateway.complete(REQUEST)
    assert primary.calls == 3

    await gateway.complete(REQUEST)  # circuito abierto: ni se intenta
    assert primary.calls == 3
    assert fallback.calls == 4

    clock.instant = T0 + timedelta(seconds=61)  # fin de la espera: se prueba una vez
    await gateway.complete(REQUEST)
    assert primary.calls == 4

    primary.error = None  # el proveedor se recupera
    clock.instant = T0 + timedelta(seconds=130)
    assert (await gateway.complete(REQUEST)).provider is ProviderName.GROQ
    assert (await gateway.complete(REQUEST)).provider is ProviderName.GROQ  # circuito cerrado


def test_a_request_needs_at_least_one_message() -> None:
    with pytest.raises(InvalidLLMRequestError):
        LLMRequest(messages=())