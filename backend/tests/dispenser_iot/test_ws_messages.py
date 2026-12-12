import json
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.contexts.dispenser_iot.application.device_events import (
    DoseDispensedReported,
    DoseTakenReported,
    HeartbeatReceived,
    JamReported,
)
from app.contexts.dispenser_iot.domain.value_objects import OperationalState
from app.contexts.dispenser_iot.interfaces.ws_messages import parse_device_message, to_event


def raw(message_type: str, payload: dict[str, Any], **extra: Any) -> str:
    return json.dumps({"type": message_type, "payload": payload, **extra})


def test_valid_messages_map_to_application_events() -> None:
    dose_id = uuid4()
    heartbeat = raw("TELEMETRY_HEARTBEAT", {"battery_percent": 80, "state": "idle"})
    assert to_event(parse_device_message(heartbeat)) == HeartbeatReceived(
        80, OperationalState.IDLE
    )
    dispensed = raw("DOSE_DISPENSED", {"dose_id": str(dose_id)})
    assert to_event(parse_device_message(dispensed)) == DoseDispensedReported(dose_id)
    taken = raw("DOSE_TAKEN", {"dose_id": str(dose_id)})
    assert to_event(parse_device_message(taken)) == DoseTakenReported(dose_id)
    assert to_event(parse_device_message(raw("JAM_DETECTED", {"dose_id": None}))) == JamReported(None)
    assert to_event(parse_device_message(raw("JAM_DETECTED", {}))) == JamReported(None)

    with_envelope = raw(
        "TELEMETRY_HEARTBEAT",
        {"battery_percent": 50, "state": "jammed"},
        id=str(uuid4()),
        sent_at="2026-12-04T13:00:00Z",
    )
    assert to_event(parse_device_message(with_envelope)) == HeartbeatReceived(
        50, OperationalState.JAMMED
    )


def test_invalid_messages_are_rejected() -> None:
    bad_heartbeat = {"battery_percent": 101, "state": "idle"}
    invalid = (
        "not json",
        '{"payload": {}}',  # sin type
        raw("UNKNOWN", {}),
        raw("PING", {}),  # es un mensaje del backend, no del dispositivo
        raw("TELEMETRY_HEARTBEAT", bad_heartbeat),
        raw("TELEMETRY_HEARTBEAT", {"battery_percent": True, "state": "idle"}),
        raw("TELEMETRY_HEARTBEAT", {"battery_percent": 80.5, "state": "idle"}),
        raw("TELEMETRY_HEARTBEAT", {"battery_percent": 50, "state": "exploding"}),
        raw("DOSE_TAKEN", {}),
        raw("DOSE_TAKEN", {"dose_id": "no-es-un-uuid"}),
        raw("TELEMETRY_HEARTBEAT", {"battery_percent": 50, "state": "idle"}, sent_at="2026-12-04T13:00:00"),
    )
    for text in invalid:
        with pytest.raises(ValidationError):
            parse_device_message(text)