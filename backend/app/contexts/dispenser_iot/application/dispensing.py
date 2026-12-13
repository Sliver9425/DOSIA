import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.contexts.dispenser_iot.application.device_events import (
    DeviceEvent,
    DoseDispensedReported,
    DoseTakenReported,
    JamReported,
)
from app.contexts.dispenser_iot.domain.entities import Dispenser, DispenseRequest
from app.contexts.dispenser_iot.domain.exceptions import (
    DeviceNotConnectedError,
    DispenseAlreadyRequestedError,
    DispenserNotFoundError,
    DoseRecordingFailedError,
)
from app.contexts.dispenser_iot.domain.ports import (
    DispenserGateway,
    DispenserStateStore,
    DosePlanPort,
    DoseRecorderPort,
)
from app.contexts.dispenser_iot.domain.repositories import (
    DispenserRegistrationRepository,
    DispenseRequestRepository,
)
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, DispenseCommand, OwnerId
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)

# Función que el WebSocket invoca con cada evento del dispositivo
DispenseTracker = Callable[[DeviceId, DeviceEvent], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class RequestDispenseCommand:
    owner_id: OwnerId
    device_id: DeviceId
    prescription_id: UUID
    schedule_id: UUID
    scheduled_for: datetime
    compartment: int | None = None


class RequestDispenseUseCase:
    def __init__(
        self,
        *,
        registrations: DispenserRegistrationRepository,
        requests: DispenseRequestRepository,
        plan: DosePlanPort,
        states: DispenserStateStore,
        gateway: DispenserGateway,
        uow: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._registrations = registrations
        self._requests = requests
        self._plan = plan
        self._states = states
        self._gateway = gateway
        self._uow = uow
        self._clock = clock

    async def execute(self, command: RequestDispenseCommand) -> DispenseRequest:
        registration = await self._registrations.get(command.device_id)
        if (
            registration is None
            or registration.owner_id != command.owner_id
            or not registration.is_active
        ):
            raise DispenserNotFoundError("Dispenser not found")

        planned = await self._plan.plan(
            owner_id=command.owner_id,
            prescription_id=command.prescription_id,
            schedule_id=command.schedule_id,
            scheduled_for=command.scheduled_for,
        )
        open_request = await self._requests.find_open_for_slot(
            planned.prescription_id, planned.schedule_id, planned.scheduled_for
        )
        if open_request is not None:
            raise DispenseAlreadyRequestedError("This dose already has an open dispense request")

        now = self._clock.now()
        request = DispenseRequest.create(
            device_id=command.device_id,
            owner_id=command.owner_id,
            prescription_id=planned.prescription_id,
            schedule_id=planned.schedule_id,
            scheduled_for=planned.scheduled_for,
            pills=planned.pills,
            compartment=command.compartment,
            requested_at=now,
        )
        order = DispenseCommand(  # valida pastillas y compartimento antes de tocar nada
            dose_id=request.id, pills=planned.pills, compartment=command.compartment
        )

        dispenser = await self._states.get(command.device_id) or Dispenser(id=command.device_id)
        dispenser.start_dispensing(now)  # falla si está desconectado, atascado u ocupado
        await self._states.save(dispenser)
        try:
            await self._requests.add(request)
            await self._uow.commit()
        except Exception:
            dispenser.cancel_dispensing()
            raise

        try:
            await self._gateway.dispense(command.device_id, order)
        except DeviceNotConnectedError:
            dispenser.cancel_dispensing()
            request.mark_failed()
            await self._requests.save(request)
            await self._uow.commit()
            raise
        return request


class TrackDispenseUseCase:
    """Sigue las órdenes de dispensado según lo que reporta el dispositivo."""

    def __init__(
        self,
        requests: DispenseRequestRepository,
        recorder: DoseRecorderPort,
        uow: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._requests = requests
        self._recorder = recorder
        self._uow = uow
        self._clock = clock

    async def execute(self, device_id: DeviceId, event: DeviceEvent) -> None:
        match event:
            case DoseDispensedReported(dose_id=dose_id):
                request = await self._load(device_id, dose_id)
                if request is not None:
                    request.mark_dispensed()
                    await self._requests.save(request)
                    await self._uow.commit()
            case JamReported(dose_id=dose_id) if dose_id is not None:
                request = await self._load(device_id, dose_id)
                if request is not None:
                    request.mark_jammed()
                    await self._requests.save(request)
                    await self._uow.commit()
            case DoseTakenReported(dose_id=dose_id):
                await self._taken(device_id, dose_id)
            case _:
                return

    async def _taken(self, device_id: DeviceId, dose_id: UUID) -> None:
        request = await self._load(device_id, dose_id)
        if request is None:
            return
        now = self._clock.now()
        if not request.mark_taken(now):
            return  # repetido: ya estaba registrada
        await self._requests.save(request)
        try:
            await self._recorder.record_taken(request, now)
        except DoseRecordingFailedError as exc:
            # La pastilla se retiró de verdad: se conserva el estado físico y se deja rastro
            logger.error("Dose %s taken but not recorded: %s", dose_id, exc)
        await self._uow.commit()

    async def _load(self, device_id: DeviceId, dose_id: UUID) -> DispenseRequest | None:
        request = await self._requests.get_for_update(dose_id)
        if request is None:
            logger.warning("Device %s reported unknown dose %s", device_id, dose_id)
            return None
        if request.device_id != device_id:
            logger.warning("Device %s reported dose %s of another device", device_id, dose_id)
            return None
        return request