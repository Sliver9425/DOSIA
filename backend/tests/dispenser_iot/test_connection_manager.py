import asyncio
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.contexts.dispenser_iot.domain.exceptions import DeviceNotConnectedError
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, DispenseCommand
from app.contexts.dispenser_iot.infrastructure.websocket_manager import (
    REPLACED_CLOSE_CODE,
    REVOKED_CLOSE_CODE,
    WebSocketConnectionManager,
)
from tests.dispenser_iot.fakes import FakeWebSocket, FixedClock, TracingWebSocket

DEVICE = DeviceId("dosia-001")
OTHER_DEVICE = DeviceId("dosia-002")


def make_manager(**kwargs: Any) -> WebSocketConnectionManager:
    clock = FixedClock(datetime(2026, 12, 4, 13, 0, tzinfo=UTC))
    return WebSocketConnectionManager(clock, **kwargs)


async def test_dispense_sends_the_contract_envelope() -> None:
    manager = make_manager()
    socket = FakeWebSocket()
    await manager.register(DEVICE, socket)
    dose_id = uuid4()

    await manager.dispense(DEVICE, DispenseCommand(dose_id=dose_id, pills=2, compartment=3))

    assert len(socket.sent) == 1
    message = json.loads(socket.sent[0])
    assert message["type"] == "DISPENSE_DOSE"
    assert message["sent_at"] == "2026-12-04T13:00:00Z"
    assert message["payload"] == {"dose_id": str(dose_id), "pills": 2, "compartment": 3}
    UUID(message["id"])  # debe ser un UUID válido


async def test_ping_sends_an_empty_payload() -> None:
    manager = make_manager()
    socket = FakeWebSocket()
    await manager.register(DEVICE, socket)
    await manager.ping(DEVICE)
    message = json.loads(socket.sent[0])
    assert message["type"] == "PING"
    assert message["payload"] == {}


async def test_sending_to_an_unknown_device_raises() -> None:
    manager = make_manager()
    with pytest.raises(DeviceNotConnectedError):
        await manager.ping(DEVICE)
    with pytest.raises(DeviceNotConnectedError):
        await manager.dispense(DEVICE, DispenseCommand(dose_id=uuid4(), pills=1))


async def test_new_connection_replaces_and_closes_the_old_one() -> None:
    manager = make_manager()
    old, new = FakeWebSocket(), FakeWebSocket()
    await manager.register(DEVICE, old)
    await manager.register(DEVICE, new)
    assert old.closed is not None
    assert old.closed[0] == REPLACED_CLOSE_CODE

    await manager.ping(DEVICE)
    assert old.sent == []
    assert len(new.sent) == 1

    manager.unregister(DEVICE, old)  # limpieza tardía de la conexión reemplazada
    assert manager.is_connected(DEVICE)
    manager.unregister(DEVICE, new)
    assert not manager.is_connected(DEVICE)


async def test_failed_send_drops_the_connection() -> None:
    manager = make_manager()
    socket = FakeWebSocket(fail_with=RuntimeError("socket closed"))
    await manager.register(DEVICE, socket)
    with pytest.raises(DeviceNotConnectedError):
        await manager.ping(DEVICE)
    assert not manager.is_connected(DEVICE)
    assert socket.closed is not None


async def test_slow_receiver_times_out_and_is_dropped() -> None:
    manager = make_manager(send_timeout=0.05)
    socket = FakeWebSocket(delay=1.0)
    await manager.register(DEVICE, socket)
    with pytest.raises(DeviceNotConnectedError):
        await manager.ping(DEVICE)
    assert not manager.is_connected(DEVICE)


async def test_connections_are_isolated_per_device() -> None:
    manager = make_manager()
    first, second = FakeWebSocket(), FakeWebSocket()
    await manager.register(DEVICE, first)
    await manager.register(OTHER_DEVICE, second)
    await manager.ping(DEVICE)
    assert len(first.sent) == 1
    assert second.sent == []


async def test_concurrent_sends_to_the_same_device_do_not_overlap() -> None:
    manager = make_manager()
    socket = TracingWebSocket()
    await manager.register(DEVICE, socket)
    await asyncio.gather(manager.ping(DEVICE), manager.ping(DEVICE))
    assert socket.trace == ["start", "end", "start", "end"]


async def test_disconnect_closes_and_forgets_the_connection() -> None:
    manager = make_manager()
    socket = FakeWebSocket()
    await manager.register(DEVICE, socket)

    await manager.disconnect(DEVICE)

    assert not manager.is_connected(DEVICE)
    assert socket.closed is not None
    assert socket.closed[0] == REVOKED_CLOSE_CODE
    await manager.disconnect(DEVICE)  # sin conexión: no falla