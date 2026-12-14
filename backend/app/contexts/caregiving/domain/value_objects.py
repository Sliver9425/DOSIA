from dataclasses import dataclass
from typing import NewType
from uuid import UUID

from app.contexts.caregiving.domain.exceptions import InvalidCareDataError

PatientId = NewType("PatientId", UUID)
CaregiverId = NewType("CaregiverId", UUID)

MAX_PENDING_INVITATIONS = 5
MAX_CAREGIVERS_PER_PATIENT = 10
MAX_NAME_LENGTH = 60


@dataclass(frozen=True, slots=True)
class DisplayName:
    """Nombre que cada parte ve de la otra (ej. "Abuela Rosa", "María")."""

    value: str

    def __post_init__(self) -> None:
        cleaned = " ".join(self.value.split())
        if not 1 <= len(cleaned) <= MAX_NAME_LENGTH:
            raise InvalidCareDataError(f"Name must have between 1 and {MAX_NAME_LENGTH} characters")
        object.__setattr__(self, "value", cleaned)