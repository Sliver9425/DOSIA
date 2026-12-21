from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.prescription_reader.application.read_prescription import (
    ReadPrescriptionPhotoUseCase,
)
from app.contexts.prescription_reader.domain.exceptions import (
    ConsentRequiredError,
    DraftQuotaExceededError,
    DraftUnavailableError,
    PhotoNotFoundError,
    UnreadablePhotoError,
)
from app.contexts.prescription_reader.domain.models import PhotoImage
from app.core.rate_limit import FailureRateLimiter
from tests.dispenser_iot.fakes import MutableClock
from tests.prescription_reader.fakes import DEFAULT_IMAGE, FakeImageSource, FakeVision

T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
PATIENT, PHOTO = uuid4(), uuid4()


def make(
    *, image: PhotoImage | None = DEFAULT_IMAGE, vision: FakeVision | None = None, quota: int = 10
) -> tuple[ReadPrescriptionPhotoUseCase, FakeImageSource, FakeVision]:
    images, vision = FakeImageSource(image), vision or FakeVision()
    limiter = FailureRateLimiter(MutableClock(T0), max_failures=quota, window=timedelta(hours=1))
    return ReadPrescriptionPhotoUseCase(images, vision, limiter), images, vision


async def run(use_case: ReadPrescriptionPhotoUseCase, *, user: str = "user-1", consent: bool = True):  # noqa: ANN201
    return await use_case.execute(user_key=user, patient_id=PATIENT, photo_id=PHOTO, consent=consent)


async def test_without_consent_nothing_is_read_or_sent_to_the_ai() -> None:
    use_case, images, vision = make()
    with pytest.raises(ConsentRequiredError):
        await run(use_case, consent=False)
    assert images.calls == []
    assert vision.requests == []


async def test_the_photo_goes_to_the_vision_model_with_an_instruction_for_its_kind() -> None:
    use_case, images, vision = make()
    draft = await run(use_case)
    assert draft.provider_used == "ollama"
    assert [m.name for m in draft.medications] == ["Losartán"]
    assert images.calls == [(PATIENT, PHOTO)]
    request = vision.requests[0]
    assert request["image"] == b"jpeg-bytes"
    assert "receta médica" in str(request["instruction"])
    assert "no transcribas datos personales" in str(request["system"]).lower()

    box_case, _, box_vision = make(image=PhotoImage(b"box-bytes", "box"))
    await run(box_case)
    assert "caja" in str(box_vision.requests[0]["instruction"])


async def test_failures_are_reported_with_their_own_errors() -> None:
    missing, _, _ = make(image=None)
    with pytest.raises(PhotoNotFoundError):
        await run(missing)
    down, _, _ = make(vision=FakeVision(error=DraftUnavailableError("down")))
    with pytest.raises(DraftUnavailableError):
        await run(down)
    garbage, _, _ = make(vision=FakeVision(text="no sé qué es esto"))
    with pytest.raises(UnreadablePhotoError):
        await run(garbage)


async def test_readings_are_limited_per_user_and_refused_attempts_do_not_count() -> None:
    use_case, _, _ = make(quota=2)
    for _ in range(5):
        with pytest.raises(ConsentRequiredError):
            await run(use_case, consent=False)  # sin consentimiento no se consume cuota
    await run(use_case)
    await run(use_case)
    with pytest.raises(DraftQuotaExceededError):
        await run(use_case)
    await run(use_case, user="user-2")  # la cuota es por usuario