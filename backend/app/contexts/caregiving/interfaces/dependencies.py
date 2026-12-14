from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

from app.contexts.caregiving.application.linking import (
    AcceptInvitationUseCase,
    CreateInvitationUseCase,
    ListCaregiversUseCase,
    ListPatientsUseCase,
    RevokeCareLinkUseCase,
)
from app.contexts.caregiving.infrastructure.repositories import (
    SqlAlchemyCareInvitationRepository,
    SqlAlchemyCareLinkRepository,
)
from app.core.clock import SystemClock
from app.core.database import SqlAlchemyUnitOfWork
from app.core.deps import ClockDep, SessionDep
from app.core.rate_limit import FailureRateLimiter


@lru_cache
def get_invitation_limiter() -> FailureRateLimiter:
    """5 códigos incorrectos por cuidador cada 15 minutos. En memoria: un solo proceso."""
    return FailureRateLimiter(SystemClock(), max_failures=5, window=timedelta(minutes=15))


@dataclass(frozen=True, slots=True)
class CaregivingUseCases:
    create_invitation: CreateInvitationUseCase
    accept_invitation: AcceptInvitationUseCase
    list_caregivers: ListCaregiversUseCase
    list_patients: ListPatientsUseCase
    revoke: RevokeCareLinkUseCase


def get_caregiving_use_cases(session: SessionDep, clock: ClockDep) -> CaregivingUseCases:
    invitations = SqlAlchemyCareInvitationRepository(session)
    links = SqlAlchemyCareLinkRepository(session)
    uow = SqlAlchemyUnitOfWork(session)
    return CaregivingUseCases(
        create_invitation=CreateInvitationUseCase(invitations, uow, clock),
        accept_invitation=AcceptInvitationUseCase(
            invitations, links, uow, clock, get_invitation_limiter()
        ),
        list_caregivers=ListCaregiversUseCase(links),
        list_patients=ListPatientsUseCase(links),
        revoke=RevokeCareLinkUseCase(links, uow, clock),
    )