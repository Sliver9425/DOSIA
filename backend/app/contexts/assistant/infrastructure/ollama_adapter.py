import base64
import logging

import httpx

from app.contexts.assistant.domain.exceptions import LLMBadResponseError, LLMUnavailableError
from app.contexts.assistant.domain.models import ChatMessage, LLMRequest, LLMResponse, ProviderName

logger = logging.getLogger(__name__)


def _serialize(message: ChatMessage) -> dict[str, object]:
    entry: dict[str, object] = {"role": message.role.value, "content": message.content}
    if message.images:
        entry["images"] = [base64.b64encode(image).decode("ascii") for image in message.images]
    return entry


class OllamaLLMAdapter:
    """Modelo local vía Ollama. Timeout amplio: en CPU, y con el modelo sin cargar, puede tardar."""

    def __init__(
        self,
        *,
        model: str,
        base_url: str = "http://localhost:11434",
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client or httpx.AsyncClient()

    @property
    def name(self) -> ProviderName:
        return ProviderName.OLLAMA

    async def complete(self, request: LLMRequest) -> LLMResponse:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [_serialize(m) for m in request.messages],
            "stream": False,
            "options": {"temperature": request.temperature, "num_predict": request.max_tokens},
        }
        if request.json_mode:
            payload["format"] = "json"

        try:
            response = await self._client.post(
                f"{self._base_url}/api/chat", json=payload, timeout=self._timeout
            )
        except httpx.TimeoutException as exc:
            raise LLMUnavailableError(self.name, "timeout") from exc
        except httpx.HTTPError as exc:
            # ConnectError = Ollama no está en marcha
            raise LLMUnavailableError(self.name, f"network_error:{type(exc).__name__}") from exc

        if response.status_code != 200:
            if response.status_code == 404:
                logger.error("Ollama model not found: run `ollama pull %s`", self._model)
            raise LLMUnavailableError(self.name, f"http_{response.status_code}")

        try:
            text = response.json()["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise LLMBadResponseError(self.name, "malformed_body") from exc
        if not isinstance(text, str) or not text.strip():
            raise LLMBadResponseError(self.name, "empty_content")
        return LLMResponse(text=text, provider=self.name, model=self._model)