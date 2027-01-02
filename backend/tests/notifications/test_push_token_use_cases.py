from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.notifications.application.notify import NotifyUsersUseCase
from app.contexts.notifications.application.tokens import (
    RegisterPushTokenUseCase,
    UnregisterPushTokenUseCase,
)
from app.contexts.notifications.domain.exceptions import InvalidPushTokenError
from app.contexts.notifications.domain.models import Platform, PushMessage, PushToken
from tests.notifications.fakes import FakePushSender, InMemoryPushTokenRepository
from tests.prescription.in_memory import FakeUnitOfWork, FixedClock

T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
USER, OTHER = uuid4(), uuid4()
TOKEN = "ExponentPushToken[abcdefghijklmnopqrstuv]"


def register_use_case(
    tokens: InMemoryPushTokenRepository, at: datetime = T0, max_per_user: int = 10
) -> RegisterPushTokenUseCase:
    return RegisterPushTokenUseCase(tokens, FakeUnitOfWork(), FixedClock(at), max_per_user=max_per_user)


def stored(user_id, value: str, minutes: int = 0) -> PushToken:  # noqa: ANN001
    moment = T0 + timedelta(minutes=minutes)
    return PushToken(uuid4(), user_id, value, Platform.ANDROID, None, moment, moment)


async def test_a_valid_token_is_registered_and_moves_with_the_device() -> None:
    tokens = InMemoryPushTokenRepository()
    await register_use_case(tokens).execute(
        user_id=USER, token=f"  {TOKEN}  ", platform=Platform.ANDROID, device_name="  Samsung   de María "
    )
    [first] = await tokens.list_for_users([USER])
    assert (first.token, first.device_name) == (TOKEN, "Samsung de María")

    later = T0 + timedelta(hours=1)  # otra cuenta inicia sesión en el mismo teléfono
    await register_use_case(tokens, at=later).execute(
        user_id=OTHER, token=TOKEN, platform=Platform.IOS, device_name=None
    )
    assert await tokens.list_for_users([USER]) == []
    [moved] = await tokens.list_for_users([OTHER])
    assert (moved.platform, moved.last_seen_at, moved.created_at) == (Platform.IOS, later, T0)


async def test_invalid_tokens_are_rejected_and_the_oldest_devices_are_pruned() -> None:
    tokens = InMemoryPushTokenRepository()
    for bad in ("", "abc", "ExponentPushToken[]", "ExponentPushToken[x]", "FCM:token", f"{TOKEN}x",
                "ExponentPushToken[ab cd efgh ijkl]"):
        with pytest.raises(InvalidPushTokenError):
            await register_use_case(tokens).execute(
                user_id=USER, token=bad, platform=Platform.ANDROID, device_name=None
            )

    for i in range(3):
        await register_use_case(tokens, at=T0 + timedelta(minutes=i), max_per_user=2).execute(
            user_id=USER,
            token=f"ExponentPushToken[device-number-{i:04d}]",
            platform=Platform.ANDROID,
            device_name=None,
        )
    assert {item.token for item in await tokens.list_for_users([USER])} == {
        "ExponentPushToken[device-number-0001]",
        "ExponentPushToken[device-number-0002]",
    }


async def test_unregister_only_removes_the_callers_token_and_is_idempotent() -> None:
    tokens = InMemoryPushTokenRepository()
    await register_use_case(tokens).execute(
        user_id=USER, token=TOKEN, platform=Platform.ANDROID, device_name=None
    )
    unregister = UnregisterPushTokenUseCase(tokens, FakeUnitOfWork())

    await unregister.execute(user_id=OTHER, token=TOKEN)  # no es suyo
    assert len(await tokens.list_for_users([USER])) == 1
    await unregister.execute(user_id=USER, token=f" {TOKEN} ")
    await unregister.execute(user_id=USER, token=TOKEN)  # repetir no falla
    assert await tokens.list_for_users([USER]) == []


async def test_notify_reaches_every_device_of_the_users_and_prunes_dead_tokens() -> None:
    tokens, uow = InMemoryPushTokenRepository(), FakeUnitOfWork()
    phone, tablet, dead, strangers = (
        "ExponentPushToken[phone-0000000001]",
        "ExponentPushToken[tablet-000000002]",
        "ExponentPushToken[dead-0000000003]",
        "ExponentPushToken[other-000000004]",
    )
    for value in (phone, tablet, dead):
        await tokens.upsert(stored(USER, value))
    await tokens.upsert(stored(OTHER, strangers))
    sender = FakePushSender(dead={dead})
    use_case = NotifyUsersUseCase(tokens, sender, uow)

    delivered = await use_case.execute(user_ids=[USER], title="T", body="B", data={"k": "v"})

    assert delivered == 2
    assert {message.to for message in sender.sent} == {phone, tablet, dead}
    assert all(message == PushMessage(message.to, "T", "B", {"k": "v"}) for message in sender.sent)
    assert {item.token for item in await tokens.list_for_users([USER])} == {phone, tablet}
    assert len(await tokens.list_for_users([OTHER])) == 1  # otro usuario: intacto
    assert uow.commits == 1

    sender.sent.clear()
    nobody = await use_case.execute(user_ids=[uuid4()], title="T", body="B", data={})
    assert nobody == 0
    assert sender.sent == []


async def test_delivery_failures_never_raise_and_keep_the_tokens() -> None:
    tokens, uow = InMemoryPushTokenRepository(), FakeUnitOfWork()
    await tokens.upsert(stored(USER, TOKEN))

    rejected = NotifyUsersUseCase(tokens, FakePushSender(deliver=False), uow)
    assert await rejected.execute(user_ids=[USER], title="T", body="B", data={}) == 0

    broken = NotifyUsersUseCase(tokens, FakePushSender(error=RuntimeError("network down")), uow)
    assert await broken.execute(user_ids=[USER], title="T", body="B", data={}) == 0

    assert len(await tokens.list_for_users([USER])) == 1
    assert uow.commits == 0