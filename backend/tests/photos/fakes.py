from datetime import datetime
from uuid import UUID

from app.contexts.photos.domain.exceptions import InvalidImageError, StorageUnavailableError
from app.contexts.photos.domain.models import Photo, ProcessedImage


class FakeStorage:
    def __init__(self, *, fail_put: bool = False, fail_delete: bool = False) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail_put = fail_put
        self.fail_delete = fail_delete

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        if self.fail_put:
            raise StorageUnavailableError("down")
        self.objects[key] = data

    async def delete(self, key: str) -> None:
        if self.fail_delete:
            raise StorageUnavailableError("down")
        self.objects.pop(key, None)

    async def get(self, key: str) -> bytes:
        if key not in self.objects:
            raise StorageUnavailableError("missing")
        return self.objects[key]

    def presigned_url(self, key: str, expires_seconds: int) -> str:
        return f"https://storage.test/{key}?expires={expires_seconds}"
    


class FakeProcessor:
    async def process(self, raw: bytes) -> ProcessedImage:
        if raw == b"bad":
            raise InvalidImageError("not an image")
        return ProcessedImage(data=raw, content_type="image/jpeg", width=10, height=10)


class FakeOwnership:
    def __init__(self) -> None:
        self.owned: set[tuple[UUID, UUID]] = set()  # (paciente, receta)

    async def belongs_to(self, patient_id: UUID, prescription_id: UUID) -> bool:
        return (patient_id, prescription_id) in self.owned


class FailingUnitOfWork:
    async def commit(self) -> None:
        raise RuntimeError("database down")


class InMemoryPhotoRepository:
    def __init__(self) -> None:
        self.items: dict[UUID, Photo] = {}
        self.links: set[tuple[UUID, UUID]] = set()  # (foto, receta)

    async def add(self, photo: Photo) -> None:
        self.items[photo.id] = photo

    async def get(self, photo_id: UUID) -> Photo | None:
        return self.items.get(photo_id)

    async def count_for_patient(self, patient_id: UUID) -> int:
        return sum(1 for p in self.items.values() if p.patient_id == patient_id)

    async def list_for_prescription(self, prescription_id: UUID) -> list[Photo]:
        found = [self.items[pid] for pid, rid in self.links if rid == prescription_id]
        return sorted(found, key=lambda photo: photo.created_at, reverse=True)

    async def attach(self, photo_id: UUID, prescription_id: UUID) -> None:
        self.links.add((photo_id, prescription_id))

    async def detach(self, photo_id: UUID, prescription_id: UUID) -> None:
        self.links.discard((photo_id, prescription_id))

    async def delete(self, photo_id: UUID) -> None:
        self.items.pop(photo_id, None)
        self.links = {(p, r) for p, r in self.links if p != photo_id}

    async def list_orphans(self, before: datetime, limit: int) -> list[Photo]:
        linked = {pid for pid, _ in self.links}
        orphans = [p for p in self.items.values() if p.created_at < before and p.id not in linked]
        return sorted(orphans, key=lambda photo: photo.created_at)[:limit]