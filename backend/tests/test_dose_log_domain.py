from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import pytest

from app.contexts.prescription.domain.entities import DoseLog
from app.contexts.prescription.domain.exceptions import InvalidValueError
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    DoseSource,
    DoseStatus,
    PrescriptionId,
    ScheduleId,
)

GUAYAQUIL = timezone(timedelta(hours=-5))


def build_log(**overrides: Any) -> DoseLog:
    params: dict[str, Any] = {
        "prescription_id": PrescriptionId(uuid4()),
        "schedule_id": ScheduleId(uuid4()),
        "client_event_id": ClientEventId(uuid4()),
        "status": DoseStatus.TAKEN,
        "scheduled_for": datetime(2026, 12, 4, 13, 0, tzinfo=UTC),
        "recorded_at": datetime(2026, 12, 4, 8, 5, tzinfo=GUAYAQUIL),
    }
    params.update(overrides)
    return DoseLog.register(**params)


def test_register_normalizes_timestamps_to_utc() -> None:
    log = build_log()
    assert log.recorded_at == datetime(2026, 12, 4, 13, 5, tzinfo=UTC)
    assert log.recorded_at.utcoffset() == timedelta(0)
    assert log.source is DoseSource.APP


def test_register_rejects_naive_datetimes() -> None:
    with pytest.raises(InvalidValueError):
        build_log(recorded_at=datetime(2026, 12, 4, 8, 5))
    with pytest.raises(InvalidValueError):
        build_log(scheduled_for=datetime(2026, 12, 4, 8, 0))