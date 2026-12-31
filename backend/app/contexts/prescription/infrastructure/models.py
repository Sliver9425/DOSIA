from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ScheduleRow(Base):
    __tablename__ = "prescription_schedules"
    __table_args__ = (CheckConstraint("days_mask BETWEEN 1 AND 127", name="ck_schedules_days_mask"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    prescription_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("prescriptions.id", ondelete="CASCADE"), index=True
    )
    dose_time: Mapped[time] = mapped_column(Time)
    days_mask: Mapped[int] = mapped_column(SmallInteger)  # bit 0 = lunes ... bit 6 = domingo


class PrescriptionRow(Base):
    __tablename__ = "prescriptions"
    __table_args__ = (
        CheckConstraint("pills_per_dose >= 1", name="ck_prescriptions_pills_positive"),
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="ck_prescriptions_dates"),
        CheckConstraint(
            "color IS NULL OR color IN ('white', 'yellow', 'orange', 'red', 'pink', "
            "'purple', 'blue', 'green', 'brown', 'gray')",
            name="ck_prescriptions_color",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    patient_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True)
    medication_name: Mapped[str] = mapped_column(String(120))
    pills_per_dose: Mapped[int] = mapped_column(SmallInteger)
    strength: Mapped[str | None] = mapped_column(String(40))
    timezone: Mapped[str] = mapped_column(String(64))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())
    nickname: Mapped[str | None] = mapped_column(String(40))
    purpose: Mapped[str | None] = mapped_column(String(80))
    color: Mapped[str | None] = mapped_column(String(16))
    monitored_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    schedules: Mapped[list[ScheduleRow]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by=ScheduleRow.dose_time
    )


class DoseLogRow(Base):
    __tablename__ = "dose_logs"
    __table_args__ = (
        UniqueConstraint("client_event_id", name="uq_dose_logs_client_event_id"),
        UniqueConstraint(
            "prescription_id", "schedule_id", "scheduled_for", name="uq_dose_logs_slot"
        ),
        CheckConstraint("status IN ('taken', 'skipped', 'missed')", name="ck_dose_logs_status"),
        CheckConstraint(
            "source IN ('app', 'dispenser', 'system')", name="ck_dose_logs_source"
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    prescription_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("prescriptions.id", ondelete="RESTRICT")
    )
    # Sin FK: el horario puede eliminarse de la receta y el historial debe conservarse
    schedule_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    client_event_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    status: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16))
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())