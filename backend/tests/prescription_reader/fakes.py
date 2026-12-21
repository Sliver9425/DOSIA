import json
from uuid import UUID

from app.contexts.prescription_reader.domain.exceptions import PhotoNotFoundError
from app.contexts.prescription_reader.domain.models import PhotoImage, VisionAnswer

DEFAULT_IMAGE = PhotoImage(b"jpeg-bytes", "prescription")
GOOD_DRAFT = json.dumps(
    {
        "is_medication_document": True,
        "medications": [
            {
                "name": "Losartán",
                "strength": "50 mg",
                "pills_per_dose": 1,
                "times_per_day": 2,
                "times": [],
                "days_of_week": None,
                "duration_days": 30,
                "confidence": "high",
            }
        ],
    }
)


class FakeImageSource:
    def __init__(self, image: PhotoImage | None = DEFAULT_IMAGE) -> None:
        self.image = image
        self.calls: list[tuple[UUID, UUID]] = []

    async def load(self, patient_id: UUID, photo_id: UUID) -> PhotoImage:
        self.calls.append((patient_id, photo_id))
        if self.image is None:
            raise PhotoNotFoundError("Photo not found")
        return self.image


class FakeVision:
    def __init__(self, text: str = GOOD_DRAFT, error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.requests: list[dict[str, object]] = []

    async def read(self, *, system: str, instruction: str, image: bytes) -> VisionAnswer:
        self.requests.append({"system": system, "instruction": instruction, "image": image})
        if self.error is not None:
            raise self.error
        return VisionAnswer(text=self.text, provider="ollama")