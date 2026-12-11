"""Crea una receta de demo para un paciente real de Supabase Auth.

Uso (desde /backend):
    python -m scripts.seed_demo --patient-id <UUID del usuario> [--time 08:00]
"""

import argparse
import asyncio
from datetime import date, time
from uuid import UUID


async def seed(patient_id: UUID, at: time, medication: str, tz: str) -> None:
    from app.contexts.prescription.domain.entities import Prescription, Schedule
    from app.contexts.prescription.domain.value_objects import (
        Dosage,
        MedicationName,
        PatientId,
        parse_timezone,
    )
    from app.contexts.prescription.infrastructure.repositories import (
        SqlAlchemyPrescriptionRepository,
    )
    from app.core.database import get_engine, get_session_factory

    prescription = Prescription.create(
        patient_id=PatientId(patient_id),
        medication=MedicationName(medication),
        dosage=Dosage(pills=1),
        timezone=parse_timezone(tz),
        start_date=date.today(),
        schedules=[Schedule.new(at)],
    )
    async with get_session_factory()() as session:
        await SqlAlchemyPrescriptionRepository(session).add(prescription)
        await session.commit()
    await get_engine().dispose()
    print(f"Receta {prescription.id} creada para el paciente {patient_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Crea una receta de demo")
    parser.add_argument("--patient-id", type=UUID, required=True)
    parser.add_argument("--time", default="08:00", help="HH:MM en hora local")
    parser.add_argument("--medication", default="Losartán 50 mg")
    parser.add_argument("--timezone", default="America/Guayaquil")
    args = parser.parse_args()
    hour, minute = (int(part) for part in args.time.split(":"))
    asyncio.run(seed(args.patient_id, time(hour, minute), args.medication, args.timezone))


if __name__ == "__main__":
    main()