from dataclasses import dataclass

from app.contexts.alerts.application.alerts import AcknowledgeAlertUseCase, ListAlertsUseCase
from app.contexts.alerts.infrastructure.repositories import SqlAlchemyAlertRepository
from app.core.database import SqlAlchemyUnitOfWork
from app.core.deps import ClockDep, SessionDep


@dataclass(frozen=True, slots=True)
class AlertsUseCases:
    list_alerts: ListAlertsUseCase
    acknowledge: AcknowledgeAlertUseCase


def get_alerts_use_cases(session: SessionDep, clock: ClockDep) -> AlertsUseCases:
    repo = SqlAlchemyAlertRepository(session)
    return AlertsUseCases(
        list_alerts=ListAlertsUseCase(repo),
        acknowledge=AcknowledgeAlertUseCase(repo, SqlAlchemyUnitOfWork(session), clock),
    )