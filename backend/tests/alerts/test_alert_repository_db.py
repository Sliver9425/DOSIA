from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.alerts.domain.entities import Alert, AlertKind
from app.contexts.alerts.infrastructure.repositories import SqlAlchemyAlertRepository

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


async def test_alerts_roundtrip_ordering_and_acknowledgement(db_session: AsyncSession) -> None:
    repo = SqlAlchemyAlertRepository(db_session)
    patient = uuid4()
    first = Alert.create(
        patient_id=patient, kind=AlertKind.DOSE_MISSED, data={"medication": "A"}, now=T0
    )
    second = Alert.create(
        patient_id=patient,
        kind=AlertKind.DOSE_MISSED,
        data={"medication": "B"},
        now=T0 + timedelta(hours=1),
    )
    await repo.add(first)
    await repo.add(second)

    listed = await repo.list_for_patient(patient, unacknowledged_only=True, limit=10)
    assert [a.id for a in listed] == [second.id, first.id]
    assert listed[0].data == {"medication": "B"}

    loaded = await repo.get_for_update(second.id)
    assert loaded is not None
    actor = uuid4()
    loaded.acknowledge(actor, T0 + timedelta(hours=2))
    await repo.save(loaded)

    pending = await repo.list_for_patient(patient, unacknowledged_only=True, limit=10)
    assert [a.id for a in pending] == [first.id]
    everything = await repo.list_for_patient(patient, unacknowledged_only=False, limit=1)
    assert [a.id for a in everything] == [second.id]
    assert everything[0].acknowledged_by == actor