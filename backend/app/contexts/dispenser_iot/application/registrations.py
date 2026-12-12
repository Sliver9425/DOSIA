from dataclasses import dataclass

from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.exceptions import (
    DispenserLimitReachedError,
    DispenserNotFoundError,
    InvalidDeviceCredentialError,
    InvalidDeviceDataError,
)
from app.contexts.dispenser_iot.domain.ports import DispenserGateway
from app.contexts.dispenser_iot.domain.repositories import DispenserRegistrationRepository
from app.contexts.dispenser_iot.domain.value_objects import (
    MAX_DISPENSERS_PER_OWNER,
    DeviceId,
    DispenserName,
    OwnerId,
)
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork


@dataclass(frozen=True, slots=True)
class RegistrationResult:
    registration: DispenserRegistration
    credential: str  # en claro: solo se entrega esta vez


async def _load_owned_active(
    registrations: DispenserRegistrationRepository,
    owner_id: OwnerId,
    device_id: DeviceId,
) -> DispenserRegistration:
    registration = await registrations.get_for_update(device_id)
    # Ajeno, inexistente o dado de baja: indistinguibles para el cliente
    if registration is None or registration.owner_id != owner_id or not registration.is_active:
        raise DispenserNotFoundError("Dispenser not found")
    return registration


class RegisterDispenserUseCase:
    def __init__(
        self, registrations: DispenserRegistrationRepository, uow: UnitOfWork, clock: Clock
    ) -> None:
        self._registrations = registrations
        self._uow = uow
        self._clock = clock

    async def execute(self, owner_id: OwnerId, name: str) -> RegistrationResult:
        active = await self._registrations.list_for_owner(owner_id)
        if len(active) >= MAX_DISPENSERS_PER_OWNER:
            raise DispenserLimitReachedError(
                f"An owner cannot have more than {MAX_DISPENSERS_PER_OWNER} active dispensers"
            )
        registration, credential = DispenserRegistration.register(
            owner_id=owner_id, name=DispenserName(name), registered_at=self._clock.now()
        )
        await self._registrations.add(registration)
        await self._uow.commit()
        return RegistrationResult(registration, credential)


class ListDispensersUseCase:
    def __init__(self, registrations: DispenserRegistrationRepository) -> None:
        self._registrations = registrations

    async def execute(self, owner_id: OwnerId) -> list[DispenserRegistration]:
        return await self._registrations.list_for_owner(owner_id)


class RotateCredentialUseCase:
    def __init__(
        self,
        registrations: DispenserRegistrationRepository,
        uow: UnitOfWork,
        gateway: DispenserGateway,
    ) -> None:
        self._registrations = registrations
        self._uow = uow
        self._gateway = gateway

    async def execute(self, owner_id: OwnerId, device_id: DeviceId) -> RegistrationResult:
        registration = await _load_owned_active(self._registrations, owner_id, device_id)
        credential = registration.rotate_credential()
        await self._registrations.save(registration)
        await self._uow.commit()
        # La conexión abierta usa la credencial anterior: se corta tras confirmar el cambio
        await self._gateway.disconnect(registration.id)
        return RegistrationResult(registration, credential)


class RevokeDispenserUseCase:
    def __init__(
        self,
        registrations: DispenserRegistrationRepository,
        uow: UnitOfWork,
        gateway: DispenserGateway,
        clock: Clock,
    ) -> None:
        self._registrations = registrations
        self._uow = uow
        self._gateway = gateway
        self._clock = clock

    async def execute(self, owner_id: OwnerId, device_id: DeviceId) -> None:
        registration = await _load_owned_active(self._registrations, owner_id, device_id)
        registration.revoke(self._clock.now())
        await self._registrations.save(registration)
        await self._uow.commit()
        await self._gateway.disconnect(registration.id)


class AuthenticateDeviceUseCase:
    """Valida la credencial de un dispositivo (la usará el WebSocket en DOS-21)."""

    def __init__(self, registrations: DispenserRegistrationRepository) -> None:
        self._registrations = registrations

    async def execute(self, device_id: str, credential: str) -> DispenserRegistration:
        try:
            device = DeviceId(device_id)
        except InvalidDeviceDataError as exc:
            raise InvalidDeviceCredentialError("Invalid device credential") from exc
        registration = await self._registrations.get(device)
        if registration is None or not registration.verify_credential(credential):
            raise InvalidDeviceCredentialError("Invalid device credential")
        return registration