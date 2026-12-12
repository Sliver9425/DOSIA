from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.contexts.dispenser_iot.application.registrations import (
    ListDispensersUseCase,
    RegisterDispenserUseCase,
    RevokeDispenserUseCase,
    RotateCredentialUseCase,
)
from app.contexts.dispenser_iot.domain.ports import DispenserGateway
from app.contexts.dispenser_iot.infrastructure.repositories import (
    SqlAlchemyDispenserRegistrationRepository,
)
from app.contexts.dispenser_iot.infrastructure.websocket_manager import (
    WebSocketConnectionManager,
)
from app.core.clock import SystemClock
from app.core.database import SqlAlchemyUnitOfWork
from app.core.deps import ClockDep, SessionDep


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