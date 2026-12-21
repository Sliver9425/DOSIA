from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.contexts.assistant.domain.exceptions import AssistantUnavailableError
from app.contexts.assistant.domain.models import LLMResponse, ProviderName
from app.contexts.photos.domain.models import Photo, PhotoKind
from app.contexts.prescription_reader.domain.exceptions import (
    DraftUnavailableError,
    PhotoNotFoundError,
)
from app.contexts.prescription_reader.domain.models import PhotoImage, VisionAnswer
from app.integrations.prescription_reader import AssistantVisionAdapter, PhotoImageSourceAdapter
from tests.photos.fakes import FakeStorage, InMemoryPhotoRepository


async def test_the_image_source_returns_bytes_and_kind_only_to_the_owner() -> None:
    photos, storage = InMemoryPhotoRepository(), FakeStorage()
    patient, photo_id = uuid4(), uuid4()
    key = f"{patient}/{photo_id}.jpg"
    await photos.add(
        Photo(photo_id, patient, PhotoKind.BOX, key, "image/jpeg", 3, 1, 1, datetime(2026, 12, 14, tzinfo=UTC))
    )
    storage.objects[key] = b"jpg"
    source = PhotoImageSourceAdapter(photos, storage)

    assert await source.load(patient, photo_id) == PhotoImage(b"jpg", "box")
    with pytest.raises(PhotoNotFoundError):
        await source.load(uuid4(), photo_id)  # otro paciente
    with pytest.raises(PhotoNotFoundError):
        await source.load(patient, uuid4())  # no existe


class FakeGateway:
    def __init__(self, error: AssistantUnavailableError | None = None) -> None:
        self.error = error
        self.requests: list = []

    async def complete(self, request):  # noqa: ANN001, ANN201
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return LLMResponse(text="{}", provider=ProviderName.OLLAMA, model="m")


async def test_the_vision_adapter_sends_the_image_without_json_mode_and_maps_failures() -> None:
    gateway = FakeGateway()
    answer = await AssistantVisionAdapter(gateway).read(system="SYS", instruction="mira", image=b"img")

    assert answer == VisionAnswer(text="{}", provider="ollama")
    request = gateway.requests[0]
    assert request.messages[0].content == "SYS"
    assert request.messages[1].content == "mira"
    assert request.messages[1].images == (b"img",)
    assert request.json_mode is False
    assert request.temperature == 0.0

    down = AssistantVisionAdapter(FakeGateway(AssistantUnavailableError("both down")))
    with pytest.raises(DraftUnavailableError):
        await down.read(system="SYS", instruction="mira", image=b"img")