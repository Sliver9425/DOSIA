from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.contexts.dispenser_iot.application.device_events import ProcessDeviceEventUseCase
from app.contexts.dispenser_iot.application.dispensing import (
    DispenseTracker,
    RequestDispenseUseCase,
)
from app.contexts.dispenser_iot.application.registrations import (
    AuthenticateDeviceUseCase,
    ListDispensersUseCase,
    RegisterDispenserUseCase,
    RevokeDispenserUseCase,
    RotateCredentialUseCase,
)
from app.contexts.dispenser_iot.application.status import GetDispenserStatusUseCase
from app.contexts.dispenser_iot.application.telemetry import (
    RecordTelemetryUseCase,
    TelemetrySampler,
)
from app.contexts.dispenser_iot.domain.entities import DispenserRegistration, TelemetryReading
from app.contexts.dispenser_iot.domain.ports import DispenserGateway
from app.contexts.dispenser_iot.infrastructure.dispense_repository import (
    SqlAlchemyDispenseRequestRepository,
)
from app.contexts.dispenser_iot.infrastructure.handshake_limiter import HandshakeRateLimiter
from app.contexts.dispenser_iot.infrastructure.repositories import (
    SqlAlchemyDispenserRegistrationRepository,
)
from app.contexts.dispenser_iot.infrastructure.state_store import InMemoryDispenserStateStore
from app.contexts.dispenser_iot.infrastructure.telemetry_repository import (
    SqlAlchemyTelemetryRepository,
)
from app.contexts.dispenser_iot.infrastructure.websocket_manager import (
    WebSocketConnectionManager,
)
from app.core.clock import SystemClock
from app.core.database import SqlAlchemyUnitOfWork, get_session_factory
from app.core.deps import ClockDep, SessionDep
from app.integrations.dispensing import build_dispense_tracker, build_dose_plan


@lru_cache
def get_connection_manager() -> WebSocketConnectionManager:
    """Una sola instancia por proceso: guarda las conexiones abiertas en memoria."""
    return WebSocketConnectionManager(SystemClock())


def get_dispenser_gateway() -> DispenserGateway:
    return get_connection_manager()


GatewayDep = Annotated[DispenserGateway, Depends(get_dispenser_gateway)]


@dataclass(frozen=True, slots=True)
class DispenserUseCases:
    register: RegisterDispenserUseCase
    list_all: ListDispensersUseCase
    rotate: RotateCredentialUseCase
    revoke: RevokeDispenserUseCase


def get_dispenser_use_cases(
    session: SessionDep, clock: ClockDep, gateway: GatewayDep
) -> DispenserUseCases:
    repo = SqlAlchemyDispenserRegistrationRepository(session)
    uow = SqlAlchemyUnitOfWork(session)
    return DispenserUseCases(
        register=RegisterDispenserUseCase(repo, uow, clock),
        list_all=ListDispensersUseCase(repo),
        rotate=RotateCredentialUseCase(repo, uow, gateway),
        revoke=RevokeDispenserUseCase(repo, uow, gateway, clock),
    )


@lru_cache
def get_state_store() -> InMemoryDispenserStateStore:
    """Estado vivo de los pastilleros: una instancia por proceso."""
    return InMemoryDispenserStateStore()


def get_process_event_use_case() -> ProcessDeviceEventUseCase:
    return ProcessDeviceEventUseCase(get_state_store(), SystemClock())


DeviceAuthenticator = Callable[[str, str], Awaitable[DispenserRegistration]]


def get_device_authenticator() -> DeviceAuthenticator:
    """Autentica con una sesión corta: la conexión WebSocket dura horas y no debe retener BD."""

    async def authenticate(device_id: str, credential: str) -> DispenserRegistration:
        async with get_session_factory()() as session:
            use_case = AuthenticateDeviceUseCase(
                SqlAlchemyDispenserRegistrationRepository(session)
            )
            return await use_case.execute(device_id, credential)

    return authenticate


def get_request_dispense_use_case(
    session: SessionDep, clock: ClockDep, gateway: GatewayDep
) -> RequestDispenseUseCase:
    return RequestDispenseUseCase(
        registrations=SqlAlchemyDispenserRegistrationRepository(session),
        requests=SqlAlchemyDispenseRequestRepository(session),
        plan=build_dose_plan(session),
        states=get_state_store(),
        gateway=gateway,
        uow=SqlAlchemyUnitOfWork(session),
        clock=clock,
    )


def get_dispense_tracker() -> DispenseTracker:
    return build_dispense_tracker()


@lru_cache
def get_telemetry_sampler() -> TelemetrySampler:
    """Una instancia por proceso: recuerda la última lectura guardada de cada pastillero."""

    async def store(reading: TelemetryReading) -> None:
        async with get_session_factory()() as session:
            await RecordTelemetryUseCase(
                SqlAlchemyTelemetryRepository(session), SqlAlchemyUnitOfWork(session)
            ).execute(reading)

    return TelemetrySampler(store, SystemClock())


@lru_cache
def get_handshake_limiter() -> HandshakeRateLimiter:
    return HandshakeRateLimiter(SystemClock())


def get_dispenser_status_use_case(
    session: SessionDep, clock: ClockDep
) -> GetDispenserStatusUseCase:
    return GetDispenserStatusUseCase(
        SqlAlchemyDispenserRegistrationRepository(session),
        get_state_store(),
        SqlAlchemyTelemetryRepository(session),
        clock,
    )