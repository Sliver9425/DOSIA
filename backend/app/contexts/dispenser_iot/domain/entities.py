import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Self
from uuid import UUID, uuid4

from app.contexts.dispenser_iot.domain.credentials import (
    credential_matches,
    generate_credential,
    hash_credential,
)
from app.contexts.dispenser_iot.domain.exceptions import (
    DispenserUnavailableError,
    InvalidDeviceDataError,
    InvalidStateTransitionError,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    HEARTBEAT_TIMEOUT,
    OPEN_DISPENSE_STATUSES,
    BatteryLevel,
    DeviceId,
    DispenseRequestStatus,
    DispenserName,
    DispenserStatus,
    OperationalState,
    OwnerId,
)


def to_utc(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidDeviceDataError(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class TelemetryReading:
    """Lectura periódica (latido) enviada por el pastillero."""

    device_id: DeviceId
    battery: BatteryLevel
    state: OperationalState
    recorded_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "recorded_at", to_utc(self.recorded_at, "recorded_at"))


class Dispenser:
    """Raíz del agregado. El dispositivo es la fuente de verdad de su estado físico."""

    def __init__(
        self,
        *,
        id: DeviceId,
        battery: BatteryLevel | None = None,
        state: OperationalState = OperationalState.IDLE,
        last_seen_at: datetime | None = None,
    ) -> None:
        self.id = id
        self.battery = battery
        self.state = state
        self.last_seen_at = to_utc(last_seen_at, "last_seen_at") if last_seen_at else None

    def status_at(
        self, now: datetime, *, timeout: timedelta = HEARTBEAT_TIMEOUT
    ) -> DispenserStatus:
        """Estado efectivo. Prioridad: desconectado > atascado > dispensando > batería baja."""
        instant = to_utc(now, "now")
        if self.last_seen_at is None or instant - self.last_seen_at > timeout:
            return DispenserStatus.DISCONNECTED
        if self.state is OperationalState.JAMMED:
            return DispenserStatus.JAMMED
        if self.state is OperationalState.DISPENSING:
            return DispenserStatus.DISPENSING
        if self.battery is not None and self.battery.is_low:
            return DispenserStatus.LOW_BATTERY
        return DispenserStatus.IDLE

    def record_heartbeat(self, reading: TelemetryReading) -> bool:
        """Aplica un latido. Devuelve False si es más antiguo que el último recibido."""
        if reading.device_id != self.id:
            raise InvalidDeviceDataError("Telemetry belongs to another device")
        if self.last_seen_at is not None and reading.recorded_at < self.last_seen_at:
            return False
        self.battery = reading.battery
        self.state = reading.state
        self.last_seen_at = reading.recorded_at
        return True

    def start_dispensing(self, now: datetime) -> None:
        status = self.status_at(now)
        if status in {
            DispenserStatus.DISCONNECTED,
            DispenserStatus.JAMMED,
            DispenserStatus.DISPENSING,
        }:
            raise DispenserUnavailableError(f"Dispenser is {status.value}")
        self.state = OperationalState.DISPENSING

    def confirm_dispensed(self, at: datetime) -> None:
        if self.state is not OperationalState.DISPENSING:
            raise InvalidStateTransitionError("Dispenser was not dispensing")
        self.state = OperationalState.IDLE
        self._touch(at)

    def report_jam(self, at: datetime) -> None:
        self.state = OperationalState.JAMMED
        self._touch(at)

    def clear_jam(self, at: datetime) -> None:
        if self.state is not OperationalState.JAMMED:
            raise InvalidStateTransitionError("Dispenser was not jammed")
        self.state = OperationalState.IDLE
        self._touch(at)

    def cancel_dispensing(self) -> None:
        """Deshace `start_dispensing` si la orden no llegó a enviarse. Sin efecto si no dispensaba."""
        if self.state is OperationalState.DISPENSING:
            self.state = OperationalState.IDLE

    def mark_seen(self, at: datetime) -> None:
        """Registra señal de vida (cualquier mensaje recibido) sin cambiar el estado."""
        self._touch(at)    

    def _touch(self, at: datetime) -> None:
        """Un evento del dispositivo demuestra que está conectado."""
        instant = to_utc(at, "at")
        if self.last_seen_at is None or instant > self.last_seen_at:
            self.last_seen_at = instant


class DispenserRegistration:
    """Raíz del agregado de identidad y acceso: quién es el dueño y con qué credencial entra."""

    def __init__(
        self,
        *,
        id: DeviceId,
        owner_id: OwnerId,
        name: DispenserName,
        credential_hash: str,
        registered_at: datetime,
        revoked_at: datetime | None = None,
    ) -> None:
        self.id = id
        self.owner_id = owner_id
        self.name = name
        self.credential_hash = credential_hash
        self.registered_at = to_utc(registered_at, "registered_at")
        self.revoked_at = to_utc(revoked_at, "revoked_at") if revoked_at else None

    @classmethod
    def register(
        cls, *, owner_id: OwnerId, name: DispenserName, registered_at: datetime
    ) -> tuple[Self, str]:
        """Crea el registro con un identificador generado.

        Devuelve también la credencial en claro: esta es la única vez que existe.
        """
        credential = generate_credential()
        registration = cls(
            id=DeviceId(f"dosia-{secrets.token_hex(6)}"),
            owner_id=owner_id,
            name=name,
            credential_hash=hash_credential(credential),
            registered_at=registered_at,
        )
        return registration, credential

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None

    def verify_credential(self, credential: str) -> bool:
        return self.is_active and credential_matches(credential, self.credential_hash)

    def rotate_credential(self) -> str:
        if not self.is_active:
            raise InvalidStateTransitionError("Dispenser registration is revoked")
        credential = generate_credential()
        self.credential_hash = hash_credential(credential)
        return credential

    def revoke(self, at: datetime) -> None:
        if self.is_active:  # idempotente
            self.revoked_at = to_utc(at, "at")

    def __eq__(self, other: object) -> bool:
        return isinstance(other, DispenserRegistration) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self.id)

class DispenseRequest:
    """Orden de dispensar enviada a un pastillero, seguida hasta que se retira la pastilla.

    El dispositivo manda: los eventos tardíos o repetidos se toleran, salvo que `taken` es final.
    """

    def __init__(
        self,
        *,
        id: UUID,
        device_id: DeviceId,
        owner_id: OwnerId,
        prescription_id: UUID,
        schedule_id: UUID,
        scheduled_for: datetime,
        pills: int,
        compartment: int | None,
        requested_at: datetime,
        status: DispenseRequestStatus = DispenseRequestStatus.REQUESTED,
        taken_at: datetime | None = None,
    ) -> None:
        self.id = id  # es el dose_id que viaja en los mensajes del dispositivo
        self.device_id = device_id
        self.owner_id = owner_id
        self.prescription_id = prescription_id
        self.schedule_id = schedule_id
        self.scheduled_for = to_utc(scheduled_for, "scheduled_for")
        self.pills = pills
        self.compartment = compartment
        self.requested_at = to_utc(requested_at, "requested_at")
        self.status = status
        self.taken_at = to_utc(taken_at, "taken_at") if taken_at else None

    @classmethod
    def create(
        cls,
        *,
        device_id: DeviceId,
        owner_id: OwnerId,
        prescription_id: UUID,
        schedule_id: UUID,
        scheduled_for: datetime,
        pills: int,
        compartment: int | None,
        requested_at: datetime,
    ) -> Self:
        return cls(
            id=uuid4(),
            device_id=device_id,
            owner_id=owner_id,
            prescription_id=prescription_id,
            schedule_id=schedule_id,
            scheduled_for=scheduled_for,
            pills=pills,
            compartment=compartment,
            requested_at=requested_at,
        )

    @property
    def occupies_slot(self) -> bool:
        return self.status in OPEN_DISPENSE_STATUSES

    def mark_dispensed(self) -> None:
        if self.status in {DispenseRequestStatus.REQUESTED, DispenseRequestStatus.JAMMED}:
            self.status = DispenseRequestStatus.DISPENSED  # JAMMED -> DISPENSED: reintento tras el atasco

    def mark_jammed(self) -> None:
        if self.status in {DispenseRequestStatus.REQUESTED, DispenseRequestStatus.DISPENSED}:
            self.status = DispenseRequestStatus.JAMMED

    def mark_failed(self) -> None:
        if self.status is not DispenseRequestStatus.REQUESTED:
            raise InvalidStateTransitionError("Only a requested dispense can fail to send")
        self.status = DispenseRequestStatus.FAILED

    def mark_taken(self, at: datetime) -> bool:
        """Devuelve True si cambió el estado; False si ya estaba tomada o falló el envío."""
        if self.status in {DispenseRequestStatus.TAKEN, DispenseRequestStatus.FAILED}:
            return False
        self.status = DispenseRequestStatus.TAKEN
        self.taken_at = to_utc(at, "taken_at")
        return True