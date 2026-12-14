from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.alerts.domain.entities import Alert, AlertKind
from app.contexts.alerts.domain.exceptions import AlertNotFoundError
from app.contexts.alerts.infrastructure.models import AlertRow


def _to_domain(row: AlertRow) -> Alert:
    return Alert(
        id=row.id,
        patient_id=row.patient_id,
        kind=AlertKind(row.kind),
        data=row.data,
        created_at=row.created_at,
        acknowledged_at=row.acknowledged_at,
        acknowledged_by=row.acknowledged_by,
    )


class SqlAlchemyAlertRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, alert: Alert) -> None:
        self._session.add(
            AlertRow(
                id=alert.id,
                patient_id=alert.patient_id,
                kind=alert.kind.value,
                data=alert.data,
                created_at=alert.created_at,
                acknowledged_at=alert.acknowledged_at,
                acknowledged_by=alert.acknowledged_by,
            )
        )
        await self._session.flush()

    async def get_for_update(self, alert_id: UUID) -> Alert | None:
        row = await self._session.get(
            AlertRow, alert_id, with_for_update=True, populate_existing=True
        )
        return _to_domain(row) if row is not None else None

    async def list_for_patient(
        self, patient_id: UUID, *, unacknowledged_only: bool, limit: int
    ) -> list[Alert]:
        statement = select(AlertRow).where(AlertRow.patient_id == patient_id)
        if unacknowledged_only:
            statement = statement.where(AlertRow.acknowledged_at.is_(None))
        statement = (
            statement.order_by(AlertRow.created_at.desc())
            .limit(limit)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(statement)
        return [_to_domain(row) for row in result.scalars()]

    async def save(self, alert: Alert) -> None:
        row = await self._session.get(AlertRow, alert.id, populate_existing=True)
        if row is None:
            raise AlertNotFoundError("Alert not found")
        row.acknowledged_at = alert.acknowledged_at
        row.acknowledged_by = alert.acknowledged_by
        await self._session.flush()