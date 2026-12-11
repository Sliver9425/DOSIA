from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.prescription.application.get_next_dose import GetNextDoseUseCase
from app.contexts.prescription.application.register_dose import RegisterDoseUseCase
from app.contexts.prescription.infrastructure.repositories import (
    SqlAlchemyDoseLogRepository,
    SqlAlchemyPrescriptionRepository,
)
from app.core.clock import Clock, SystemClock
from app.core.database import SqlAlchemyUnitOfWork, get_session

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_clock() -> Clock:
    return SystemClock()


ClockDep = Annotated[Clock, Depends(get_clock)]


def get_register_dose_use_case(session: SessionDep, clock: ClockDep) -> RegisterDoseUseCase:
    return RegisterDoseUseCase(
        SqlAlchemyPrescriptionRepository(session),
        SqlAlchemyDoseLogRepository(session),
        SqlAlchemyUnitOfWork(session),
        clock,
    )


def get_next_dose_use_case(session: SessionDep, clock: ClockDep) -> GetNextDoseUseCase:
    return GetNextDoseUseCase(SqlAlchemyPrescriptionRepository(session), clock)