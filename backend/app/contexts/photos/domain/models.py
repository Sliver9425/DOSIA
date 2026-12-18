from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class PhotoKind(StrEnum):
    PRESCRIPTION = "prescription"  # la receta en papel
    BOX = "box"  # la caja del medicamento


@dataclass(frozen=True, slots=True)
class Photo:
    id: UUID
    patient_id: UUID
    kind: PhotoKind
    storage_key: str
    content_type: str
    size_bytes: int
    width: int
    height: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ProcessedImage:
    data: bytes
    content_type: str
    width: int
    height: int