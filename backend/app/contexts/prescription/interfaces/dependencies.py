from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.prescription.application.get_next_dose import GetNextDoseUseCase
from app.contexts.prescription.application.prescriptions import (
    AddScheduleUseCase,
    CreatePrescriptionUseCase,
    DeactivatePrescriptionUseCase,
    GetPrescriptionUseCase,
    ListPrescriptionsUseCase,
    RemoveScheduleUseCase,
    UpdatePrescriptionUseCase,
)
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
    return GetNextDoseUseCase(
        SqlAlchemyPrescriptionRepository(session), SqlAlchemyDoseLogRepository(session), clock
    )


@dataclass(frozen=True, slots=True)
class PrescriptionUseCases:
    create: CreatePrescriptionUseCase
    list_all: ListPrescriptionsUseCase
    get: GetPrescriptionUseCase
    update: UpdatePrescriptionUseCase
    deactivate: DeactivatePrescriptionUseCase
    add_schedule: AddScheduleUseCase
    remove_schedule: RemoveScheduleUseCase


def get_prescription_use_cases(session: SessionDep, clock: ClockDep) -> PrescriptionUseCases:
    repo = SqlAlchemyPrescriptionRepository(session)
    uow = SqlAlchemyUnitOfWork(session)
    return PrescriptionUseCases(
        create=CreatePrescriptionUseCase(repo, uow, clock),
        list_all=ListPrescriptionsUseCase(repo),
        get=GetPrescriptionUseCase(repo),
        update=UpdatePrescriptionUseCase(repo, uow),
        deactivate=DeactivatePrescriptionUseCase(repo, uow),
        add_schedule=AddScheduleUseCase(repo, uow, clock),
        remove_schedule=RemoveScheduleUseCase(repo, uow),
    )