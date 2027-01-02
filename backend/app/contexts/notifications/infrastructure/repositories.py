from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.notifications.domain.models import Platform, PushToken
from app.contexts.notifications.infrastructure.models import PushTokenRow


def _to_domain(row: PushTokenRow) -> PushToken:
    return PushToken(
        id=row.id,
        user_id=row.user_id,
        token=row.token,
        platform=Platform(row.platform),
        device_name=row.device_name,
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
    )


class SqlAlchemyPushTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(self, token: PushToken) -> None:
        statement = insert(PushTokenRow).values(
            id=token.id,
            user_id=token.user_id,
            token=token.token,
            platform=token.platform.value,
            device_name=token.device_name,
            created_at=token.created_at,
            last_seen_at=token.last_seen_at,
        )
        statement = statement.on_conflict_do_update(
            index_elements=[PushTokenRow.token],
            set_={
                "user_id": statement.excluded.user_id,
                "platform": statement.excluded.platform,
                "device_name": statement.excluded.device_name,
                "last_seen_at": statement.excluded.last_seen_at,
            },
        )
        await self._session.execute(statement)

    async def list_for_users(self, user_ids: Sequence[UUID]) -> list[PushToken]:
        if not user_ids:
            return []
        statement = select(PushTokenRow).where(PushTokenRow.user_id.in_(list(user_ids)))
        rows = (await self._session.execute(statement)).scalars()
        return [_to_domain(row) for row in rows]

    async def delete(self, token: str, user_id: UUID) -> None:
        await self._session.execute(
            delete(PushTokenRow).where(PushTokenRow.token == token, PushTokenRow.user_id == user_id)
        )

    async def delete_many(self, tokens: Sequence[str]) -> None:
        if tokens:
            await self._session.execute(delete(PushTokenRow).where(PushTokenRow.token.in_(list(tokens))))

    async def prune(self, user_id: UUID, keep: int) -> None:
        newest = (
            select(PushTokenRow.id)
            .where(PushTokenRow.user_id == user_id)
            .order_by(PushTokenRow.last_seen_at.desc())
            .limit(keep)
        )
        await self._session.execute(
            delete(PushTokenRow).where(PushTokenRow.user_id == user_id, PushTokenRow.id.not_in(newest))
        )