import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.contexts.dispenser_iot.application.device_events import ProcessDeviceEventUseCase
from app.contexts.dispenser_iot.application.dispensing import TrackDispenseUseCase
from app.contexts.dispenser_iot.application.registrations import AuthenticateDeviceUseCase
from app.contexts.dispenser_iot.application.telemetry import TelemetrySampler
from app.contexts.dispenser_iot.domain.entities import (
    Dispenser,
    DispenseRequest,
    DispenserRegistration,
    TelemetryReading,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    DispenseCommand,
    DispenseRequestStatus,
    DispenserName,
    DispenserStatus,
    OperationalState,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.handshake_limiter import HandshakeRateLimiter
from app.contexts.dispenser_iot.infrastructure.state_store import InMemoryDispenserStateStore
from app.contexts.dispenser_iot.infrastructure.websocket_manager import (
    REPLACED_CLOSE_CODE,
    WebSocketConnectionManager,
)
from app.contexts.dispenser_iot.interfaces.dependencies import (
    get_connection_manager,
    get_device_authenticator,
    get_dispense_tracker,
    get_handshake_limiter,
    get_process_event_use_case,
    get_telemetry_sampler,
)
from app.contexts.dispenser_iot.interfaces.ws import MAX_MESSAGE_BYTES
from tests.dispenser_iot.fakes import (
    FakeRecorder,
    FakeUnitOfWork,
    FixedClock,
    InMemoryDispenseRequestRepository,
    InMemoryRegistrationRepository,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


@dataclass
class WsEnv:
    client: TestClient
    device_id: str
    credential: str
    states: InMemoryDispenserStateStore
    manager: WebSocketConnectionManager
    requests: InMemoryDispenseRequestRepository
    recorder: FakeRecorder
    stored: list[TelemetryReading]

    @property
    def path(self) -> str:
        return f"/ws/dispenser/{self.device_id}"

    @property
    def url(self) -> str:
        return f"{self.path}?token={self.credential}"

    def state(self) -> Dispenser | None:
        # Se lee desde el mismo bucle de eventos que usa el servidor
        return self.client.portal.call(self.states.get, DeviceId(self.device_id))


def message(message_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {"type": message_type, "payload": payload}


def heartbeat(battery: int = 80, state: str = "idle") -> dict[str, Any]:
    return message("TELEMETRY_HEARTBEAT", {"battery_percent": battery, "state": state})


def sync(ws: Any) -> None:
    """Barrera: el servidor procesa en orden, así que recibir esta respuesta confirma lo previo."""
    ws.send_text("barrier")
    reply = ws.receive_json()
    assert reply["type"] == "ERROR"
    assert reply["payload"]["code"] == "invalid_message"


@pytest.fixture
def ws_env(fastapi_app: FastAPI) -> Iterator[WsEnv]:
    registrations = InMemoryRegistrationRepository()
    registration, credential = DispenserRegistration.register(
        owner_id=OwnerId(uuid4()), name=DispenserName("Sala"), registered_at=T0
    )
    registrations.items[registration.id] = registration
    clock = FixedClock(T0)
    states = InMemoryDispenserStateStore()
    manager = WebSocketConnectionManager(clock)
    requests = InMemoryDispenseRequestRepository()
    recorder = FakeRecorder()
    stored: list[TelemetryReading] = []

    async def store(reading: TelemetryReading) -> None:
        stored.append(reading)

    authenticate = AuthenticateDeviceUseCase(registrations)
    process = ProcessDeviceEventUseCase(states, clock)
    tracker = TrackDispenseUseCase(requests, recorder, FakeUnitOfWork(), clock)
    sampler = TelemetrySampler(store, clock)
    limiter = HandshakeRateLimiter(clock, max_failures=3)

    fastapi_app.dependency_overrides[get_device_authenticator] = lambda: authenticate.execute
    fastapi_app.dependency_overrides[get_process_event_use_case] = lambda: process
    fastapi_app.dependency_overrides[get_connection_manager] = lambda: manager
    fastapi_app.dependency_overrides[get_dispense_tracker] = lambda: tracker.execute
    fastapi_app.dependency_overrides[get_telemetry_sampler] = lambda: sampler
    fastapi_app.dependency_overrides[get_handshake_limiter] = lambda: limiter
    with TestClient(fastapi_app) as client:
        yield WsEnv(
            client, registration.id.value, credential, states, manager, requests, recorder, stored
        )
def test_rejects_missing_wrong_and_unknown_credentials(ws_env: WsEnv) -> None:
    attempts = (
        ws_env.path,
        f"{ws_env.path}?token=dsk_incorrecta",
        f"/ws/dispenser/dosia-unknown?token={ws_env.credential}",
    )
    for url in attempts:
        with pytest.raises(WebSocketDisconnect), ws_env.client.websocket_connect(url):
            pass
    assert not ws_env.manager.is_connected(DeviceId(ws_env.device_id))


def test_accepts_the_credential_as_bearer_header_or_query_parameter(ws_env: WsEnv) -> None:
    headers = {"Authorization": f"Bearer {ws_env.credential}"}
    with ws_env.client.websocket_connect(ws_env.path, headers=headers) as ws:
        sync(ws)
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        sync(ws)


def test_heartbeat_updates_the_dispenser_state(ws_env: WsEnv) -> None:
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        ws.send_json(heartbeat(battery=15))
        sync(ws)
        assert ws_env.manager.is_connected(DeviceId(ws_env.device_id))

    dispenser = ws_env.state()
    assert dispenser is not None
    assert dispenser.battery == BatteryLevel(15)
    assert dispenser.status_at(T0 + timedelta(seconds=10)) is DispenserStatus.LOW_BATTERY


def test_device_events_drive_the_state_machine(ws_env: WsEnv) -> None:
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        ws.send_json(heartbeat())
        sync(ws)
        dispenser = ws_env.state()
        assert dispenser is not None
        dispenser.start_dispensing(T0 + timedelta(seconds=1))  # lo hará DISPENSE_DOSE (DOS-22)
        dose_id = str(uuid4())

        ws.send_json(message("DOSE_DISPENSED", {"dose_id": dose_id}))
        sync(ws)
        assert dispenser.state is OperationalState.IDLE

        ws.send_json(message("DOSE_TAKEN", {"dose_id": dose_id}))
        sync(ws)
        assert dispenser.state is OperationalState.IDLE

        ws.send_json(message("JAM_DETECTED", {"dose_id": None}))
        sync(ws)
        assert dispenser.state is OperationalState.JAMMED


def test_dose_dispensed_without_a_known_dispense_is_tolerated(ws_env: WsEnv) -> None:
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        ws.send_json(message("DOSE_DISPENSED", {"dose_id": str(uuid4())}))
        sync(ws)  # si el servidor hubiera respondido con un error, esta barrera fallaría

    dispenser = ws_env.state()
    assert dispenser is not None
    assert dispenser.state is OperationalState.IDLE
    assert dispenser.last_seen_at == T0


def test_invalid_messages_get_an_error_and_the_connection_survives(ws_env: WsEnv) -> None:
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        for bad in ("not json", json.dumps(message("UNKNOWN", {})), json.dumps(heartbeat(101))):
            ws.send_text(bad)
            assert ws.receive_json()["payload"]["code"] == "invalid_message"
        ws.send_bytes(b"\x00\x01")
        assert ws.receive_json()["payload"]["code"] == "invalid_message"

        ws.send_json(heartbeat(battery=42))
        sync(ws)

    dispenser = ws_env.state()
    assert dispenser is not None
    assert dispenser.battery == BatteryLevel(42)


def test_oversized_messages_close_the_connection(ws_env: WsEnv) -> None:
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        ws.send_text("x" * (MAX_MESSAGE_BYTES + 1))
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
    assert closed.value.code == 1009


def test_a_new_connection_replaces_the_previous_one(ws_env: WsEnv) -> None:
    with ws_env.client.websocket_connect(ws_env.url) as first:
        sync(first)
        with ws_env.client.websocket_connect(ws_env.url) as second:
            sync(second)
            with pytest.raises(WebSocketDisconnect) as closed:
                first.receive_text()
            assert closed.value.code == REPLACED_CLOSE_CODE
            assert ws_env.manager.is_connected(DeviceId(ws_env.device_id))


def test_backend_messages_reach_the_connected_device(ws_env: WsEnv) -> None:
    device = DeviceId(ws_env.device_id)
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        sync(ws)

        ws_env.client.portal.call(ws_env.manager.ping, device)
        assert ws.receive_json()["type"] == "PING"

        command = DispenseCommand(dose_id=uuid4(), pills=1)
        ws_env.client.portal.call(ws_env.manager.dispense, device, command)
        received = ws.receive_json()
        assert received["type"] == "DISPENSE_DOSE"
        assert received["payload"]["pills"] == 1


def test_dispense_progress_is_tracked_and_the_taken_dose_is_recorded(ws_env: WsEnv) -> None:
    request = DispenseRequest.create(
        device_id=DeviceId(ws_env.device_id),
        owner_id=OwnerId(uuid4()),
        prescription_id=uuid4(),
        schedule_id=uuid4(),
        scheduled_for=T0,
        pills=1,
        compartment=None,
        requested_at=T0,
    )
    ws_env.client.portal.call(ws_env.requests.add, request)

    with ws_env.client.websocket_connect(ws_env.url) as ws:
        ws.send_json(message("DOSE_DISPENSED", {"dose_id": str(request.id)}))
        sync(ws)
        assert request.status is DispenseRequestStatus.DISPENSED

        ws.send_json(message("DOSE_TAKEN", {"dose_id": str(request.id)}))
        sync(ws)

    assert request.status is DispenseRequestStatus.TAKEN
    assert [recorded for recorded, _ in ws_env.recorder.recorded] == [request]


def test_heartbeats_are_sampled_before_being_stored(ws_env: WsEnv) -> None:
    with ws_env.client.websocket_connect(ws_env.url) as ws:
        ws.send_json(heartbeat(battery=80))
        ws.send_json(heartbeat(battery=79))  # dentro del intervalo: no se guarda
        ws.send_json(heartbeat(battery=78, state="jammed"))  # cambio de estado: se guarda
        sync(ws)

    assert [(r.battery.percent, r.state) for r in ws_env.stored] == [
        (80, OperationalState.IDLE),
        (78, OperationalState.JAMMED),
    ]


def test_repeated_failed_handshakes_are_rate_limited(ws_env: WsEnv) -> None:
    for _ in range(3):
        with pytest.raises(WebSocketDisconnect), ws_env.client.websocket_connect(
            f"{ws_env.path}?token=dsk_incorrecta"
        ):
            pass

    # Con la credencial correcta, pero la IP ya está bloqueada
    with pytest.raises(WebSocketDisconnect), ws_env.client.websocket_connect(ws_env.url):
        pass
    assert not ws_env.manager.is_connected(DeviceId(ws_env.device_id))