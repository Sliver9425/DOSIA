from functools import lru_cache

from app.contexts.dispenser_iot.domain.ports import DispenserGateway
from app.contexts.dispenser_iot.infrastructure.websocket_manager import (
    WebSocketConnectionManager,
)
from app.core.clock import SystemClock


@lru_cache
def get_connection_manager() -> WebSocketConnectionManager:
    """Una sola instancia por proceso: guarda las conexiones abiertas en memoria."""
    return WebSocketConnectionManager(SystemClock())


def get_dispenser_gateway() -> DispenserGateway:
    return get_connection_manager()