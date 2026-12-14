from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DispenserRow(Base):
    __tablename__ = "dispensers"

    device_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True)
    name: Mapped[str] = mapped_column(String(60))
    credential_hash: Mapped[str] = mapped_column(String(64))
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DispenseRequestRow(Base):
    __tablename__ = "dispense_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'dispensed', 'taken', 'jammed', 'failed')",
            name="ck_dispense_requests_status",
        ),
        Index(
            "uq_dispense_requests_open_slot",
            "prescription_id",
            "schedule_id",
            "scheduled_for",
            unique=True,
            postgresql_where=text("status IN ('requested', 'dispensed', 'taken')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    device_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("dispensers.device_id", ondelete="RESTRICT")
    )
    owner_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    prescription_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    schedule_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    pills: Mapped[int] = mapped_column(SmallInteger)
    compartment: Mapped[int | None] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(16))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TelemetrySampleRow(Base):
    __tablename__ = "telemetry_samples"
    __table_args__ = (
        CheckConstraint(
            "battery_percent BETWEEN 0 AND 100", name="ck_telemetry_samples_battery"
        ),
        CheckConstraint(
            "state IN ('idle', 'dispensing', 'jammed')", name="ck_telemetry_samples_state"
        ),
    )

    device_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("dispensers.device_id", ondelete="CASCADE"), primary_key=True
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, index=True
    )
    battery_percent: Mapped[int] = mapped_column(SmallInteger)
    state: Mapped[str] = mapped_column(String(16))