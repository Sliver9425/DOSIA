import asyncio
import json
import logging
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC
from typing import Any
from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect

from app.contexts.dispenser_iot.domain.exceptions import DeviceNotConnectedError
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, DispenseCommand
from app.core.clock import Clock

logger = logging.getLogger(__name__)

SEND_TIMEOUT_SECONDS = 5.0
REPLACED_CLOSE_CODE = 4001  # la conexión fue sustituida por otra más reciente
SEND_FAILED_CLOSE_CODE = 1011
REVOKED_CLOSE_CODE = 4003  # credencial revocada o rotada


@dataclass(slots=True)
class _Connection:
    websocket: WebSocket
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class WebSocketConnectionManager:
    """Adaptador de DispenserGateway sobre WebSockets.

    Mantiene una conexión por dispositivo, en memoria: solo es válido con un único proceso.
    """

    def __init__(self, clock: Clock, *, send_timeout: float = SEND_TIMEOUT_SECONDS) -> None:
        self._clock = clock
        self._send_timeout = send_timeout
        self._connections: dict[DeviceId, _Connection] = {}

    def is_connected(self, device_id: DeviceId) -> bool:
        return device_id in self._connections

    async def register(self, device_id: DeviceId, websocket: WebSocket) -> None:
        """Registra un socket ya aceptado. Si había otro para ese dispositivo, lo reemplaza."""
        previous = self._connections.get(device_id)
        self._connections[device_id] = _Connection(websocket)
        if previous is not None:
            await self._close_quietly(
                previous.websocket, REPLACED_CLOSE_CODE, "Replaced by a newer connection"
            )

    def unregister(self, device_id: DeviceId, websocket: WebSocket) -> None:
        """Elimina la conexión solo si sigue siendo la registrada (ignora sockets reemplazados)."""
        current = self._connections.get(device_id)
        if current is not None and current.websocket is websocket:
            del self._connections[device_id]

    async def disconnect(self, device_id: DeviceId) -> None:
        """Cierra la conexión del dispositivo si existe. No falla si no hay ninguna."""
        connection = self._connections.pop(device_id, None)
        if connection is not None:
            await self._close_quietly(
                connection.websocket, REVOKED_CLOSE_CODE, "Credential revoked or rotated"
            )

    async def dispense(self, device_id: DeviceId, command: DispenseCommand) -> None:
        await self._send(
            device_id,
            "DISPENSE_DOSE",
            {
                "dose_id": str(command.dose_id),
                "pills": command.pills,
                "compartment": command.compartment,
            },
        )

    async def ping(self, device_id: DeviceId) -> None:
        await self._send(device_id, "PING", {})

    async def send_error(self, device_id: DeviceId, code: str, message: str) -> None:
        await self._send(device_id, "ERROR", {"code": code, "message": message})

    async def _send(self, device_id: DeviceId, message_type: str, payload: dict[str, Any]) -> None:
        connection = self._connections.get(device_id)
        if connection is None:
            raise DeviceNotConnectedError(f"Device {device_id} is not connected")
        message = json.dumps(
            {
                "type": message_type,
                "id": str(uuid4()),
                "sent_at": self._clock.now().astimezone(UTC).isoformat().replace("+00:00", "Z"),
                "payload": payload,
            }
        )
        try:
            async with connection.lock:
                await asyncio.wait_for(
                    connection.websocket.send_text(message), timeout=self._send_timeout
                )
        except (TimeoutError, OSError, RuntimeError, WebSocketDisconnect) as exc:
            logger.warning("Send to %s failed (%s); dropping connection", device_id, type(exc).__name__)
            self.unregister(device_id, connection.websocket)
            await self._close_quietly(connection.websocket, SEND_FAILED_CLOSE_CODE, "Send failed")
            raise DeviceNotConnectedError(f"Could not reach device {device_id}") from exc

    @staticmethod
    async def _close_quietly(websocket: WebSocket, code: int, reason: str) -> None:
        with suppress(Exception):  # el socket puede estar ya cerrado
            await websocket.close(code=code, reason=reason)