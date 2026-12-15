import json
from collections.abc import Callable

import httpx
import pytest

from app.contexts.assistant.domain.exceptions import LLMBadResponseError, LLMUnavailableError
from app.contexts.assistant.domain.models import ChatMessage, ChatRole, LLMRequest, ProviderName
from app.contexts.assistant.infrastructure.groq_adapter import GroqLLMAdapter
from app.contexts.assistant.infrastructure.ollama_adapter import OllamaLLMAdapter

REQUEST = LLMRequest(
    messages=(
        ChatMessage(ChatRole.SYSTEM, "Responde en JSON"),
        ChatMessage(ChatRole.USER, "¿Puedo tomar ibuprofeno con losartán?"),
    ),
    temperature=0.1,
    max_tokens=500,
)
Handler = Callable[[httpx.Request], httpx.Response]


def client_for(handler: Handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def groq(handler: Handler, api_key: str = "gsk_test") -> GroqLLMAdapter:
    return GroqLLMAdapter(api_key=api_key, model="openai/gpt-oss-120b", client=client_for(handler))


def ollama(handler: Handler) -> OllamaLLMAdapter:
    return OllamaLLMAdapter(model="llama3.2", client=client_for(handler))


def raise_timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("too slow", request=request)


def raise_network(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("connection refused", request=request)


BAD_BODIES = (
    httpx.Response(200, json={}),
    httpx.Response(200, json={"choices": []}),
    httpx.Response(200, json={"choices": [{"message": {"content": "  "}}]}),
    httpx.Response(200, text="not json"),
)


async def test_groq_sends_an_openai_compatible_request_and_returns_the_text() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = {"model": "openai/gpt-oss-120b", "choices": [{"message": {"content": '{"a": 1}'}}]}
        return httpx.Response(200, json=body)

    response = await groq(handler).complete(REQUEST)

    assert response.text == '{"a": 1}'
    assert response.provider is ProviderName.GROQ
    [request] = seen
    assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer gsk_test"
    payload = json.loads(request.content)
    assert payload["model"] == "openai/gpt-oss-120b"
    assert payload["messages"][0] == {"role": "system", "content": "Responde en JSON"}
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["reasoning_effort"] == "low"
    assert payload["max_completion_tokens"] == 500
    assert payload["temperature"] == 0.1


async def test_groq_failures_are_classified_so_the_gateway_can_fall_back() -> None:
    for status in (429, 500, 503, 401, 403, 404, 400):
        with pytest.raises(LLMUnavailableError):
            await groq(lambda request, s=status: httpx.Response(s, json={})).complete(REQUEST)
    for handler in (raise_timeout, raise_network):
        with pytest.raises(LLMUnavailableError):
            await groq(handler).complete(REQUEST)
    for body in BAD_BODIES:
        with pytest.raises(LLMBadResponseError):
            await groq(lambda request, b=body: b).complete(REQUEST)

    calls: list[httpx.Request] = []
    without_key = groq(lambda request: calls.append(request) or httpx.Response(200), api_key="")
    with pytest.raises(LLMUnavailableError):
        await without_key.complete(REQUEST)
    assert calls == []  # sin clave ni siquiera se intenta la petición


async def test_ollama_sends_a_non_streaming_json_request() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": '{"a": 1}'}})

    response = await ollama(handler).complete(REQUEST)

    assert response.text == '{"a": 1}'
    assert response.provider is ProviderName.OLLAMA
    assert response.model == "llama3.2"
    [request] = seen
    assert str(request.url) == "http://localhost:11434/api/chat"
    payload = json.loads(request.content)
    assert payload["stream"] is False
    assert payload["format"] == "json"
    assert payload["options"] == {"temperature": 0.1, "num_predict": 500}


async def test_ollama_failures_are_classified() -> None:
    for handler in (raise_timeout, raise_network):  # Ollama apagado o muy lento
        with pytest.raises(LLMUnavailableError):
            await ollama(handler).complete(REQUEST)
    for status in (404, 500):  # modelo sin descargar o error interno
        with pytest.raises(LLMUnavailableError):
            await ollama(lambda request, s=status: httpx.Response(s, json={})).complete(REQUEST)
    for body in (
        httpx.Response(200, json={}),
        httpx.Response(200, json={"message": {"content": ""}}),
        httpx.Response(200, text="not json"),
    ):
        with pytest.raises(LLMBadResponseError):
            await ollama(lambda request, b=body: b).complete(REQUEST)