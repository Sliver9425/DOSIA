import base64
import logging

import httpx

from app.contexts.assistant.domain.exceptions import LLMBadResponseError, LLMUnavailableError
from app.contexts.assistant.domain.models import ChatMessage, LLMRequest, LLMResponse, ProviderName

logger = logging.getLogger(__name__)


def _serialize(message: ChatMessage) -> dict[str, object]:
    if not message.images:
        return {"role": message.role.value, "content": message.content}
    parts: list[dict[str, object]] = [{"type": "text", "text": message.content}]
    for image in message.images:  # las imágenes son siempre JPEG (las prepara el procesador de fotos)
        encoded = base64.b64encode(image).decode("ascii")
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}})
    return {"role": message.role.value, "content": parts}


class GroqLLMAdapter:
    """API compatible con OpenAI de Groq. Timeout estricto: Groq es rápido, si tarda, falla."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.groq.com/openai/v1",
        timeout: float = 8.0,
        reasoning_effort: str | None = "low",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._reasoning_effort = reasoning_effort
        self._client = client or httpx.AsyncClient()

    @property
    def name(self) -> ProviderName:
        return ProviderName.GROQ

    async def complete(self, request: LLMRequest) -> LLMResponse:
        if not self._api_key:
            raise LLMUnavailableError(self.name, "no_api_key")
        if not self._model:
            raise LLMUnavailableError(self.name, "no_model")  # p. ej. GROQ_VISION_MODEL vacío

        payload: dict[str, object] = {
            "model": self._model,
            "messages": [_serialize(m) for m in request.messages],
            "temperature": request.temperature,
            "max_completion_tokens": request.max_tokens,
        }
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}
        if self._reasoning_effort:
            payload["reasoning_effort"] = self._reasoning_effort

        try:
            response = await self._client.post(
                f"{self._base_url}/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {self._api_key}"},
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise LLMUnavailableError(self.name, "timeout") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(self.name, f"network_error:{type(exc).__name__}") from exc

        if response.status_code == 429:
            raise LLMUnavailableError(self.name, "rate_limited")
        if response.status_code >= 500:
            raise LLMUnavailableError(self.name, f"server_error_{response.status_code}")
        if response.status_code != 200:
            logger.error(
                "Groq rejected the request (HTTP %s): check GROQ_API_KEY and GROQ_MODEL",
                response.status_code,
            )
            raise LLMUnavailableError(self.name, f"http_{response.status_code}")

        try:
            body = response.json()
            text = body["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMBadResponseError(self.name, "malformed_body") from exc
        if not isinstance(text, str) or not text.strip():
            raise LLMBadResponseError(self.name, "empty_content")
        return LLMResponse(text=text, provider=self.name, model=body.get("model", self._model))