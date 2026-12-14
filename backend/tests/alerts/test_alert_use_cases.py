from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.alerts.application.alerts import AcknowledgeAlertUseCase, ListAlertsUseCase
from app.contexts.alerts.domain.entities import Alert, AlertKind
from app.contexts.alerts.domain.exceptions import AlertNotFoundError
from tests.alerts.in_memory import InMemoryAlertRepository
from tests.prescription.in_memory import FakeUnitOfWork, FixedClock

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
PATIENT = uuid4()


def make_alert(hours: int, patient_id=PATIENT) -> Alert:  # noqa: ANN001
    return Alert.create(
        patient_id=patient_id,
        kind=AlertKind.DOSE_MISSED,
        data={"medication": "Losartán 50 mg"},
        now=T0 + timedelta(hours=hours),
    )


async def test_list_is_newest_first_filtered_limited_and_scoped_to_the_patient() -> None:
    repo = InMemoryAlertRepository()
    old, new, done = make_alert(0), make_alert(1), make_alert(2)
    done.acknowledge(uuid4(), T0 + timedelta(hours=3))
    foreign = make_alert(5, patient_id=uuid4())
    for alert in (old, new, done, foreign):
        await repo.add(alert)
    use_case = ListAlertsUseCase(repo)

    assert await use_case.execute(PATIENT) == [new, old] or [a.id for a in await use_case.execute(PATIENT)] == [new.id, old.id]
    everything = await use_case.execute(PATIENT, unacknowledged_only=False)
    assert [a.id for a in everything] == [done.id, new.id, old.id]
    limited = await use_case.execute(PATIENT, unacknowledged_only=False, limit=1)
    assert [a.id for a in limited] == [done.id]


async def test_acknowledge_records_the_first_actor_and_is_scoped_to_the_patient() -> None:
    repo, uow = InMemoryAlertRepository(), FakeUnitOfWork()
    alert = make_alert(0)
    await repo.add(alert)
    use_case = AcknowledgeAlertUseCase(repo, uow, FixedClock(T0 + timedelta(hours=3)))
    first, second = uuid4(), uuid4()

    result = await use_case.execute(PATIENT, alert.id, first)
    assert result.acknowledged_by == first
    assert result.acknowledged_at == T0 + timedelta(hours=3)
    assert uow.commits == 1

    again = await use_case.execute(PATIENT, alert.id, second)  # gana el primero
    assert again.acknowledged_by == first
    assert uow.commits == 1

    with pytest.raises(AlertNotFoundError):
        await use_case.execute(uuid4(), alert.id, first)  # alerta de otro paciente
    with pytest.raises(AlertNotFoundError):
        await use_case.execute(PATIENT, uuid4(), first)