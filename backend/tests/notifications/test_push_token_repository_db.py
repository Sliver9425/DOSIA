from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.notifications.domain.models import Platform, PushToken
from app.contexts.notifications.infrastructure.repositories import SqlAlchemyPushTokenRepository

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def make(user_id, value: str, minutes: int = 0, platform: Platform = Platform.ANDROID) -> PushToken:  # noqa: ANN001
    return PushToken(uuid4(), user_id, value, platform, None, NOW, NOW + timedelta(minutes=minutes))


async def test_tokens_upsert_move_prune_and_delete(db_session: AsyncSession) -> None:
    repo = SqlAlchemyPushTokenRepository(db_session)
    user, other = uuid4(), uuid4()
    values = [f"ExponentPushToken[db-test-{uuid4().hex[:12]}]" for _ in range(3)]
    for index, value in enumerate(values):
        await repo.upsert(make(user, value, index))
    assert {item.token for item in await repo.list_for_users([user])} == set(values)

    await repo.upsert(make(other, values[0], 10, Platform.IOS))  # el token cambia de usuario
    assert [item.token for item in await repo.list_for_users([other])] == [values[0]]
    assert len(await repo.list_for_users([user])) == 2

    await repo.prune(user, keep=1)
    assert [item.token for item in await repo.list_for_users([user])] == [values[2]]

    await repo.delete(values[2], other)  # no es suyo: no hace nada
    assert len(await repo.list_for_users([user])) == 1
    await repo.delete(values[2], user)
    await repo.delete_many([values[0]])
    assert await repo.list_for_users([user, other]) == []