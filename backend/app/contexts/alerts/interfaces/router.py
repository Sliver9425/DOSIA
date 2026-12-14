from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.contexts.alerts.domain.entities import Alert, AlertKind
from app.contexts.alerts.interfaces.dependencies import AlertsUseCases, get_alerts_use_cases
from app.core.schemas import ErrorResponse
from app.core.security import CurrentUser
from app.integrations.access import ActingPatient, PathPatient

patient_alerts_router = APIRouter(prefix="/patients", tags=["alerts"])
alerts_router = APIRouter(prefix="/alerts", tags=["alerts"])

UseCasesDep = Annotated[AlertsUseCases, Depends(get_alerts_use_cases)]


class AlertResponse(BaseModel):
    id: UUID
    patient_id: UUID
    kind: AlertKind
    data: dict[str, str]
    created_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by: UUID | None

    @classmethod
    def from_domain(cls, alert: Alert) -> Self:
        return cls(
            id=alert.id,
            patient_id=alert.patient_id,
            kind=alert.kind,
            data=alert.data,
            created_at=alert.created_at,
            acknowledged_at=alert.acknowledged_at,
            acknowledged_by=alert.acknowledged_by,
        )


@patient_alerts_router.get(
    "/{patient_id}/alerts",
    response_model=list[AlertResponse],
    summary="Alertas del paciente (más recientes primero)",
    description="Accesible para el paciente y sus cuidadores vinculados.",
)
async def list_alerts(
    patient_id: PathPatient,
    use_cases: UseCasesDep,
    unacknowledged_only: bool = True,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AlertResponse]:
    alerts = await use_cases.list_alerts.execute(
        patient_id, unacknowledged_only=unacknowledged_only, limit=limit
    )
    return [AlertResponse.from_domain(alert) for alert in alerts]


@alerts_router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertResponse,
    summary="Marcar una alerta como atendida (idempotente)",
    description="Un cuidador debe indicar `patient_id` en la consulta.",
    responses={404: {"model": ErrorResponse, "description": "alert_not_found"}},
)
async def acknowledge_alert(
    alert_id: UUID, patient_id: ActingPatient, user: CurrentUser, use_cases: UseCasesDep
) -> AlertResponse:
    alert = await use_cases.acknowledge.execute(patient_id, alert_id, user.user_id)
    return AlertResponse.from_domain(alert)