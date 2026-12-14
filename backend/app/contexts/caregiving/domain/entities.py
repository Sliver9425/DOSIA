from datetime import UTC, datetime, timedelta
from typing import Self
from uuid import UUID, uuid4

from app.contexts.caregiving.domain.codes import format_code, generate_code, hash_code
from app.contexts.caregiving.domain.exceptions import InvalidCareDataError, InvalidInvitationError
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId

INVITATION_TTL = timedelta(hours=24)


def to_utc(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidCareDataError(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


class CareInvitation:
    """Código de un solo uso con el que un paciente invita a un cuidador."""

    def __init__(
        self,
        *,
        id: UUID,
        patient_id: PatientId,
        patient_name: DisplayName,
        code_hash: str,
        created_at: datetime,
        expires_at: datetime,
        accepted_at: datetime | None = None,
    ) -> None:
        self.id = id
        self.patient_id = patient_id
        self.patient_name = patient_name
        self.code_hash = code_hash
        self.created_at = to_utc(created_at, "created_at")
        self.expires_at = to_utc(expires_at, "expires_at")
        self.accepted_at = to_utc(accepted_at, "accepted_at") if accepted_at else None

    @classmethod
    def create(
        cls, *, patient_id: PatientId, patient_name: DisplayName, now: datetime
    ) -> tuple[Self, str]:
        """Devuelve la invitación y el código legible: es la única vez que existe en claro."""
        instant = to_utc(now, "now")
        code = generate_code()
        invitation = cls(
            id=uuid4(),
            patient_id=patient_id,
            patient_name=patient_name,
            code_hash=hash_code(code),
            created_at=instant,
            expires_at=instant + INVITATION_TTL,
        )
        return invitation, format_code(code)

    def is_usable(self, now: datetime) -> bool:
        return self.accepted_at is None and to_utc(now, "now") < self.expires_at

    def accept(self, now: datetime) -> None:
        if not self.is_usable(now):
            raise InvalidInvitationError("Invalid or expired invitation")
        self.accepted_at = to_utc(now, "now")


class CareLink:
    """Autorización activa de un cuidador sobre los datos de un paciente."""

    def __init__(
        self,
        *,
        id: UUID,
        patient_id: PatientId,
        caregiver_id: CaregiverId,
        patient_name: DisplayName,
        caregiver_name: DisplayName,
        created_at: datetime,
        revoked_at: datetime | None = None,
    ) -> None:
        self.id = id
        self.patient_id = patient_id
        self.caregiver_id = caregiver_id
        self.patient_name = patient_name
        self.caregiver_name = caregiver_name
        self.created_at = to_utc(created_at, "created_at")
        self.revoked_at = to_utc(revoked_at, "revoked_at") if revoked_at else None

    @classmethod
    def create(
        cls,
        *,
        patient_id: PatientId,
        caregiver_id: CaregiverId,
        patient_name: DisplayName,
        caregiver_name: DisplayName,
        now: datetime,
    ) -> Self:
        return cls(
            id=uuid4(),
            patient_id=patient_id,
            caregiver_id=caregiver_id,
            patient_name=patient_name,
            caregiver_name=caregiver_name,
            created_at=now,
        )

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None

    def revoke(self, at: datetime) -> None:
        if self.is_active:  # idempotente
            self.revoked_at = to_utc(at, "at")

    def __eq__(self, other: object) -> bool:
        return isinstance(other, CareLink) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self.id)