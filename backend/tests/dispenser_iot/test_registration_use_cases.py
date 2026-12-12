from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.contexts.dispenser_iot.application.registrations import (
    AuthenticateDeviceUseCase,
    ListDispensersUseCase,
    RegisterDispenserUseCase,
    RevokeDispenserUseCase,
    RotateCredentialUseCase,
)
from app.contexts.dispenser_iot.domain.exceptions import (
    DispenserLimitReachedError,
    DispenserNotFoundError,
    InvalidDeviceCredentialError,
)
from app.contexts.dispenser_iot.domain.value_objects import MAX_DISPENSERS_PER_OWNER, OwnerId
from tests.dispenser_iot.fakes import (
    FakeGateway,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRegistrationRepository,
)

NOW = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


@dataclass
class Ctx:
    repo: InMemoryRegistrationRepository
    uow: FakeUnitOfWork
    gateway: FakeGateway
    register: RegisterDispenserUseCase
    list_all: ListDispensersUseCase
    rotate: RotateCredentialUseCase
    revoke: RevokeDispenserUseCase
    authenticate: AuthenticateDeviceUseCase


def make_ctx() -> Ctx:
    repo = InMemoryRegistrationRepository()
    uow = FakeUnitOfWork()
    gateway = FakeGateway()
    clock = FixedClock(NOW)
    return Ctx(
        repo=repo,
        uow=uow,
        gateway=gateway,
        register=RegisterDispenserUseCase(repo, uow, clock),
        list_all=ListDispensersUseCase(repo),
        rotate=RotateCredentialUseCase(repo, uow, gateway),
        revoke=RevokeDispenserUseCase(repo, uow, gateway, clock),
        authenticate=AuthenticateDeviceUseCase(repo),
    )


async def test_register_persists_commits_and_issues_a_working_credential() -> None:
    ctx, owner = make_ctx(), OwnerId(uuid4())
    result = await ctx.register.execute(owner, "  Pastillero  sala ")
    assert result.registration.name.value == "Pastillero sala"
    assert result.credential.startswith("dsk_")
    assert ctx.uow.commits == 1

    authenticated = await ctx.authenticate.execute(result.registration.id.value, result.credential)
    assert authenticated.owner_id == owner


async def test_owner_limit_counts_only_active_dispensers() -> None:
    ctx, owner = make_ctx(), OwnerId(uuid4())
    first = await ctx.register.execute(owner, "P0")
    for index in range(1, MAX_DISPENSERS_PER_OWNER):
        await ctx.register.execute(owner, f"P{index}")
    with pytest.raises(DispenserLimitReachedError):
        await ctx.register.execute(owner, "Extra")

    await ctx.revoke.execute(owner, first.registration.id)
    await ctx.register.execute(owner, "Extra")  # la baja libera un cupo


async def test_list_returns_only_the_owners_active_dispensers() -> None:
    ctx = make_ctx()
    alice, bob = OwnerId(uuid4()), OwnerId(uuid4())
    kept = await ctx.register.execute(alice, "Sala")
    dropped = await ctx.register.execute(alice, "Cuarto")
    await ctx.register.execute(bob, "Otro")
    await ctx.revoke.execute(alice, dropped.registration.id)

    assert await ctx.list_all.execute(alice) == [kept.registration]
    assert len(await ctx.list_all.execute(bob)) == 1


async def test_rotation_replaces_the_credential_and_drops_the_live_connection() -> None:
    ctx, owner = make_ctx(), OwnerId(uuid4())
    created = await ctx.register.execute(owner, "Sala")
    device_id = created.registration.id

    rotated = await ctx.rotate.execute(owner, device_id)

    assert rotated.credential != created.credential
    await ctx.authenticate.execute(device_id.value, rotated.credential)
    with pytest.raises(InvalidDeviceCredentialError):
        await ctx.authenticate.execute(device_id.value, created.credential)
    assert ctx.gateway.disconnected == [device_id]
    assert ctx.uow.commits == 2


async def test_revoke_blocks_authentication_and_cannot_be_repeated() -> None:
    ctx, owner = make_ctx(), OwnerId(uuid4())
    created = await ctx.register.execute(owner, "Sala")
    device_id = created.registration.id

    await ctx.revoke.execute(owner, device_id)

    with pytest.raises(InvalidDeviceCredentialError):
        await ctx.authenticate.execute(device_id.value, created.credential)
    assert ctx.gateway.disconnected == [device_id]
    with pytest.raises(DispenserNotFoundError):
        await ctx.revoke.execute(owner, device_id)
    with pytest.raises(DispenserNotFoundError):
        await ctx.rotate.execute(owner, device_id)


async def test_another_owner_cannot_rotate_or_revoke() -> None:
    ctx, owner, intruder = make_ctx(), OwnerId(uuid4()), OwnerId(uuid4())
    created = await ctx.register.execute(owner, "Sala")
    device_id = created.registration.id

    with pytest.raises(DispenserNotFoundError):
        await ctx.rotate.execute(intruder, device_id)
    with pytest.raises(DispenserNotFoundError):
        await ctx.revoke.execute(intruder, device_id)
    assert ctx.uow.commits == 1
    assert ctx.gateway.disconnected == []


async def test_every_authentication_failure_looks_the_same() -> None:
    ctx, owner = make_ctx(), OwnerId(uuid4())
    created = await ctx.register.execute(owner, "Sala")
    device_id = created.registration.id.value

    attempts = (
        ctx.authenticate.execute("dosia-unknown", created.credential),  # no existe
        ctx.authenticate.execute(device_id, "dsk_incorrecta"),  # credencial equivocada
        ctx.authenticate.execute("../etc", created.credential),  # identificador mal formado
    )
    for attempt in attempts:
        with pytest.raises(InvalidDeviceCredentialError):
            await attempt