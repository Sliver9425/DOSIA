from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.photos.domain.models import Photo, PhotoKind
from app.contexts.photos.infrastructure.models import PhotoLinkRow, PhotoRow


def _to_domain(row: PhotoRow) -> Photo:
    return Photo(
        id=row.id,
        patient_id=row.patient_id,
        kind=PhotoKind(row.kind),
        storage_key=row.storage_key,
        content_type=row.content_type,
        size_bytes=row.size_bytes,
        width=row.width,
        height=row.height,
        created_at=row.created_at,
    )


class SqlAlchemyPhotoRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, photo: Photo) -> None:
        self._session.add(
            PhotoRow(
                id=photo.id,
                patient_id=photo.patient_id,
                kind=photo.kind.value,
                storage_key=photo.storage_key,
                content_type=photo.content_type,
                size_bytes=photo.size_bytes,
                width=photo.width,
                height=photo.height,
                created_at=photo.created_at,
            )
        )
        await self._session.flush()

    async def get(self, photo_id: UUID) -> Photo | None:
        row = await self._session.get(PhotoRow, photo_id, populate_existing=True)
        return _to_domain(row) if row is not None else None

    async def count_for_patient(self, patient_id: UUID) -> int:
        statement = select(func.count()).select_from(PhotoRow).where(PhotoRow.patient_id == patient_id)
        return (await self._session.execute(statement)).scalar_one()

    async def list_for_prescription(self, prescription_id: UUID) -> list[Photo]:
        statement = (
            select(PhotoRow)
            .join(PhotoLinkRow, PhotoLinkRow.photo_id == PhotoRow.id)
            .where(PhotoLinkRow.prescription_id == prescription_id)
            .order_by(PhotoRow.created_at.desc())
        )
        return [_to_domain(row) for row in (await self._session.execute(statement)).scalars()]

    async def attach(self, photo_id: UUID, prescription_id: UUID) -> None:
        statement = (
            insert(PhotoLinkRow)
            .values(photo_id=photo_id, prescription_id=prescription_id)
            .on_conflict_do_nothing()
        )
        await self._session.execute(statement)

    async def detach(self, photo_id: UUID, prescription_id: UUID) -> None:
        await self._session.execute(
            delete(PhotoLinkRow).where(
                PhotoLinkRow.photo_id == photo_id, PhotoLinkRow.prescription_id == prescription_id
            )
        )

    async def delete(self, photo_id: UUID) -> None:
        await self._session.execute(delete(PhotoRow).where(PhotoRow.id == photo_id))

    async def list_orphans(self, before: datetime, limit: int) -> list[Photo]:
        linked = select(PhotoLinkRow.photo_id).where(PhotoLinkRow.photo_id == PhotoRow.id).exists()
        statement = (
            select(PhotoRow)
            .where(PhotoRow.created_at < before, ~linked)
            .order_by(PhotoRow.created_at)
            .limit(limit)
        )
        return [_to_domain(row) for row in (await self._session.execute(statement)).scalars()]