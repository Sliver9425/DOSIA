import logging
from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket
from pydantic import ValidationError

from app.contexts.dispenser_iot.application.device_events import ProcessDeviceEventUseCase
from app.contexts.dispenser_iot.application.dispensing import DispenseTracker
from app.contexts.dispenser_iot.application.telemetry import TelemetrySampler
from app.contexts.dispenser_iot.domain.exceptions import (
    DeviceNotConnectedError,
    InvalidDeviceCredentialError,
)
from app.contexts.dispenser_iot.domain.value_objects import DeviceId
from app.contexts.dispenser_iot.infrastructure.handshake_limiter import HandshakeRateLimiter
from app.contexts.dispenser_iot.infrastructure.websocket_manager import (
    WebSocketConnectionManager,
)
from app.contexts.dispenser_iot.interfaces.dependencies import (
    DeviceAuthenticator,
    get_connection_manager,
    get_device_authenticator,
    get_dispense_tracker,
    get_handshake_limiter,
    get_process_event_use_case,
    get_telemetry_sampler,
)
from app.contexts.dispenser_iot.interfaces.ws_messages import parse_device_message, to_event
from app.core.errors import DomainError

logger = logging.getLogger(__name__)

MAX_MESSAGE_BYTES = 4096
POLICY_VIOLATION = 1008
MESSAGE_TOO_BIG = 1009

router = APIRouter()

AuthenticatorDep = Annotated[DeviceAuthenticator, Depends(get_device_authenticator)]
ProcessDep = Annotated[ProcessDeviceEventUseCase, Depends(get_process_event_use_case)]
ManagerDep = Annotated[WebSocketConnectionManager, Depends(get_connection_manager)]
TrackerDep = Annotated[DispenseTracker, Depends(get_dispense_tracker)]
SamplerDep = Annotated[TelemetrySampler, Depends(get_telemetry_sampler)]
LimiterDep = Annotated[HandshakeRateLimiter, Depends(get_handshake_limiter)]


def extract_credential(websocket: WebSocket) -> str | None:
    """Cabecera `Authorization: Bearer` (dispositivos) o `?token=` (gemelo en el navegador)."""
    scheme, _, value = websocket.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer" and value.strip():
        return value.strip()
    return websocket.query_params.get("token")


async def reply_error(
    manager: WebSocketConnectionManager, device: DeviceId, code: str, message: str
) -> None:
    with suppress(DeviceNotConnectedError):
        await manager.send_error(device, code, message)


@router.websocket("/ws/dispenser/{device_id}")
async def dispenser_socket(
    websocket: WebSocket,
    device_id: str,
    authenticate: AuthenticatorDep,
    process: ProcessDep,
    manager: ManagerDep,
    track: TrackerDep,
    sampler: SamplerDep,
    limiter: LimiterDep,
) -> None:
    client_key = websocket.client.host if websocket.client else "unknown"
    if limiter.is_blocked(client_key):
        # Sin tocar la BD: se responde igual que un rechazo normal
        await websocket.close(code=POLICY_VIOLATION)
        return

    credential = extract_credential(websocket)
    try:
        if credential is None:
            raise InvalidDeviceCredentialError("Missing credential")
        registration = await authenticate(device_id, credential)
    except InvalidDeviceCredentialError:
        limiter.record_failure(client_key)
        # Antes de aceptar: el handshake se rechaza sin revelar el motivo
        await websocket.close(code=POLICY_VIOLATION)
        return

    await websocket.accept()
    device = registration.id
    await manager.register(device, websocket)
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            text = message.get("text")
            if text is None:
                await reply_error(manager, device, "invalid_message", "Only text frames")
                continue
            if len(text.encode("utf-8")) > MAX_MESSAGE_BYTES:
                await websocket.close(code=MESSAGE_TOO_BIG)
                break
            try:
                event = to_event(parse_device_message(text))
                await process.execute(device, event)
                await track(device, event)
                await sampler.on_event(device, event)
            except ValidationError:
                await reply_error(manager, device, "invalid_message", "Invalid message")
            except DomainError as exc:
                logger.warning("Device %s message rejected: %s", device, exc)
                await reply_error(manager, device, "rejected", str(exc))
            except Exception:
                # Un fallo transitorio (por ejemplo, la BD) no debe desconectar al pastillero
                logger.exception("Unexpected error handling a message from %s", device)
                await reply_error(manager, device, "internal_error", "Internal error")
    finally:
        manager.unregister(device, websocket)