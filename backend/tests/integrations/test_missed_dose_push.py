from datetime import UTC, datetime
from uuid import uuid4

from app.contexts.alerts.domain.entities import Alert, AlertKind
from app.contexts.caregiving.domain.entities import CareLink
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
from app.contexts.notifications.application.notify import NotifyUsersUseCase
from app.contexts.notifications.domain.models import Platform, PushToken
from app.contexts.prescription.domain.value_objects import PatientId as PrescriptionPatientId
from app.contexts.prescription.domain.value_objects import PrescriptionId
from app.integrations.missed_dose_push import CaregiverPushDispatcher
from app.integrations.missed_doses import AlertingMissedDoseNotifier
from tests.caregiving.in_memory import InMemoryCareLinkRepository
from tests.notifications.fakes import FakePushSender, InMemoryPushTokenRepository
from tests.prescription.in_memory import FakeUnitOfWork, FixedClock

T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def missed_alert(patient_id) -> Alert:  # noqa: ANN001
    return Alert.create(
        patient_id=patient_id,
        kind=AlertKind.DOSE_MISSED,
        data={"prescription_id": str(uuid4()), "medication": "Losartán 50 mg", "scheduled_for": "x"},
        now=T0,
    )


def link(patient_id, caregiver_id) -> CareLink:  # noqa: ANN001
    return CareLink.create(
        patient_id=PatientId(patient_id),
        caregiver_id=CaregiverId(caregiver_id),
        patient_name=DisplayName("Abuela"),
        caregiver_name=DisplayName("Cuidador"),
        now=T0,
    )


async def register(tokens: InMemoryPushTokenRepository, user_id, value: str) -> None:  # noqa: ANN001
    await tokens.upsert(PushToken(uuid4(), user_id, value, Platform.ANDROID, None, T0, T0))


async def test_each_caregiver_device_gets_a_private_notice_with_a_deep_link() -> None:
    patient, maria, juan = uuid4(), uuid4(), uuid4()
    links, tokens, sender = InMemoryCareLinkRepository(), InMemoryPushTokenRepository(), FakePushSender()
    links.items.extend([link(patient, maria), link(patient, juan)])
    await register(tokens, maria, "ExponentPushToken[maria-phone-0001]")
    await register(tokens, maria, "ExponentPushToken[maria-tablet-001]")
    await register(tokens, juan, "ExponentPushToken[juan-phone-00001]")
    await register(tokens, patient, "ExponentPushToken[patient-phone-01]")  # el paciente no recibe este aviso
    alert = missed_alert(patient)

    await CaregiverPushDispatcher(
        links, NotifyUsersUseCase(tokens, sender, FakeUnitOfWork())
    ).dose_missed([alert])

    assert len(sender.sent) == 3
    for message in sender.sent:
        assert message.title == "Toma sin registrar"
        assert message.body == "Abuela no registró una toma. Abre Dosia para ver los detalles."
        assert "Losartán" not in message.title + message.body  # nada de salud en la pantalla bloqueada
        assert message.data == {
            "type": "dose_missed",
            "patient_id": str(patient),
            "alert_id": str(alert.id),
            "count": "1",
        }


async def test_several_alerts_make_one_notice_and_patients_without_caregivers_send_nothing() -> None:
    patient, caregiver = uuid4(), uuid4()
    links, tokens, sender = InMemoryCareLinkRepository(), InMemoryPushTokenRepository(), FakePushSender()
    links.items.append(link(patient, caregiver))
    await register(tokens, caregiver, "ExponentPushToken[caregiver-phone1]")
    dispatcher = CaregiverPushDispatcher(links, NotifyUsersUseCase(tokens, sender, FakeUnitOfWork()))

    await dispatcher.dose_missed([missed_alert(patient), missed_alert(patient)])
    [message] = sender.sent
    assert message.body == "Abuela tiene 2 tomas sin registrar. Abre Dosia para ver los detalles."
    assert message.data["count"] == "2"

    sender.sent.clear()
    await dispatcher.dose_missed([missed_alert(uuid4())])  # paciente sin cuidadores vinculados
    assert sender.sent == []


class FakeAlerts:
    def __init__(self) -> None:
        self.items: list[Alert] = []

    async def add(self, alert: Alert) -> None:
        self.items.append(alert)


async def test_the_missed_dose_notifier_keeps_the_alerts_it_creates_for_the_push_step() -> None:
    alerts = FakeAlerts()
    notifier = AlertingMissedDoseNotifier(alerts, FixedClock(T0))  # type: ignore[arg-type]

    await notifier.dose_missed(
        patient_id=PrescriptionPatientId(uuid4()),
        prescription_id=PrescriptionId(uuid4()),
        medication="Losartán 50 mg",
        scheduled_for=T0,
    )

    assert len(alerts.items) == 1
    assert notifier.created == alerts.items