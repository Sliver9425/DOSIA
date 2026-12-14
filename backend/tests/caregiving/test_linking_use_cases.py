import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.caregiving.application.linking import (
    AcceptInvitationUseCase,
    CreateInvitationUseCase,
    ListCaregiversUseCase,
    ListPatientsUseCase,
    RevokeCareLinkUseCase,
)
from app.contexts.caregiving.domain.codes import hash_code
from app.contexts.caregiving.domain.entities import INVITATION_TTL
from app.contexts.caregiving.domain.exceptions import (
    AlreadyLinkedError,
    CareLimitReachedError,
    CareLinkNotFoundError,
    InvalidInvitationError,
    TooManyAttemptsError,
)
from app.contexts.caregiving.domain.value_objects import (
    MAX_CAREGIVERS_PER_PATIENT,
    MAX_PENDING_INVITATIONS,
    CaregiverId,
    PatientId,
)
from app.core.rate_limit import FailureRateLimiter
from tests.caregiving.in_memory import (
    FakeUnitOfWork,
    InMemoryCareLinkRepository,
    InMemoryInvitationRepository,
    MutableClock,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
PATIENT = PatientId(uuid4())
CAREGIVER = CaregiverId(uuid4())


@dataclass
class Ctx:
    invitations: InMemoryInvitationRepository
    links: InMemoryCareLinkRepository
    uow: FakeUnitOfWork
    clock: MutableClock
    create: CreateInvitationUseCase
    accept: AcceptInvitationUseCase
    list_caregivers: ListCaregiversUseCase
    list_patients: ListPatientsUseCase
    revoke: RevokeCareLinkUseCase


def make_ctx() -> Ctx:
    invitations, links = InMemoryInvitationRepository(), InMemoryCareLinkRepository()
    uow, clock = FakeUnitOfWork(), MutableClock(T0)
    limiter = FailureRateLimiter(clock, max_failures=5, window=timedelta(minutes=15))
    return Ctx(
        invitations=invitations,
        links=links,
        uow=uow,
        clock=clock,
        create=CreateInvitationUseCase(invitations, uow, clock),
        accept=AcceptInvitationUseCase(invitations, links, uow, clock, limiter),
        list_caregivers=ListCaregiversUseCase(links),
        list_patients=ListPatientsUseCase(links),
        revoke=RevokeCareLinkUseCase(links, uow, clock),
    )


async def test_create_returns_a_readable_code_and_stores_only_its_hash() -> None:
    ctx = make_ctx()
    result = await ctx.create.execute(PATIENT, "Abuela Rosa")

    assert re.fullmatch(r"[A-Z2-9]{5}-[A-Z2-9]{5}", result.code)
    stored = ctx.invitations.items[result.invitation.id]
    assert stored.code_hash == hash_code(result.code)
    assert result.code.replace("-", "") not in stored.code_hash
    assert stored.expires_at == T0 + INVITATION_TTL

    for _ in range(MAX_PENDING_INVITATIONS - 1):
        await ctx.create.execute(PATIENT, "Abuela Rosa")
    with pytest.raises(CareLimitReachedError):
        await ctx.create.execute(PATIENT, "Abuela Rosa")


async def test_accepting_links_both_sides_and_consumes_the_code() -> None:
    ctx = make_ctx()
    created = await ctx.create.execute(PATIENT, "Abuela Rosa")

    # Se tolera minúsculas y falta de guion
    link = await ctx.accept.execute(CAREGIVER, created.code.lower().replace("-", ""), " María ")

    assert (link.patient_id, link.caregiver_id) == (PATIENT, CAREGIVER)
    assert link.patient_name.value == "Abuela Rosa"
    assert link.caregiver_name.value == "María"
    assert ctx.invitations.items[created.invitation.id].accepted_at == T0
    assert ctx.uow.commits == 2
    with pytest.raises(InvalidInvitationError):
        await ctx.accept.execute(CaregiverId(uuid4()), created.code, "Luis")  # un solo uso


async def test_invalid_expired_duplicate_and_over_limit_acceptances_are_rejected() -> None:
    ctx = make_ctx()
    with pytest.raises(InvalidInvitationError):
        await ctx.accept.execute(CAREGIVER, "AAAAA-AAAAA", "María")  # no existe

    expired = await ctx.create.execute(PATIENT, "Abuela")
    ctx.clock.instant = T0 + INVITATION_TTL + timedelta(seconds=1)
    with pytest.raises(InvalidInvitationError):
        await ctx.accept.execute(CAREGIVER, expired.code, "María")

    ctx.clock.instant = T0
    first = await ctx.create.execute(PATIENT, "Abuela")
    await ctx.accept.execute(CAREGIVER, first.code, "María")
    second = await ctx.create.execute(PATIENT, "Abuela")
    with pytest.raises(AlreadyLinkedError):
        await ctx.accept.execute(CAREGIVER, second.code, "María")
    assert ctx.invitations.items[second.invitation.id].accepted_at is None  # no se consume

    for _ in range(MAX_CAREGIVERS_PER_PATIENT - 1):
        invitation = await ctx.create.execute(PATIENT, "Abuela")
        await ctx.accept.execute(CaregiverId(uuid4()), invitation.code, "Otro")
    with pytest.raises(CareLimitReachedError):
        await ctx.accept.execute(CaregiverId(uuid4()), second.code, "Uno más")


async def test_repeated_wrong_codes_block_even_a_valid_code_until_the_window_passes() -> None:
    ctx = make_ctx()
    for _ in range(5):
        with pytest.raises(InvalidInvitationError):
            await ctx.accept.execute(CAREGIVER, "AAAAA-AAAAA", "María")

    created = await ctx.create.execute(PATIENT, "Abuela")
    with pytest.raises(TooManyAttemptsError):
        await ctx.accept.execute(CAREGIVER, created.code, "María")

    ctx.clock.instant = T0 + timedelta(minutes=16)
    link = await ctx.accept.execute(CAREGIVER, created.code, "María")
    assert link.is_active


async def test_listing_and_revoking_links() -> None:
    ctx = make_ctx()
    created = await ctx.create.execute(PATIENT, "Abuela Rosa")
    link = await ctx.accept.execute(CAREGIVER, created.code, "María")
    assert await ctx.list_caregivers.execute(PATIENT) == [link]
    assert await ctx.list_patients.execute(CAREGIVER) == [link]

    await ctx.revoke.execute(PATIENT, CAREGIVER)
    assert await ctx.list_caregivers.execute(PATIENT) == []
    assert await ctx.list_patients.execute(CAREGIVER) == []
    with pytest.raises(CareLinkNotFoundError):
        await ctx.revoke.execute(PATIENT, CAREGIVER)

    again = await ctx.create.execute(PATIENT, "Abuela Rosa")
    await ctx.accept.execute(CAREGIVER, again.code, "María")  # tras la baja se puede volver a vincular