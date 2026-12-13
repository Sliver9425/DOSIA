"""tablas de prescription: recetas, horarios y registros de toma

Revision ID: 0002
Revises: 0001
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RLS_TABLES = ("prescriptions", "prescription_schedules", "dose_logs", "alembic_version")


def upgrade() -> None:
    op.create_table(
        "prescriptions",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("patient_id", UUID, nullable=False),
        sa.Column("medication_name", sa.String(120), nullable=False),
        sa.Column("pills_per_dose", sa.SmallInteger(), nullable=False),
        sa.Column("strength", sa.String(40), nullable=True),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.CheckConstraint("pills_per_dose >= 1", name="ck_prescriptions_pills_positive"),
        sa.CheckConstraint(
            "end_date IS NULL OR end_date >= start_date", name="ck_prescriptions_dates"
        ),
    )
    op.create_index("ix_prescriptions_patient_id", "prescriptions", ["patient_id"])

    op.create_table(
        "prescription_schedules",
        sa.Column("id", UUID, primary_key=True),
        sa.Column(
            "prescription_id",
            UUID,
            sa.ForeignKey("prescriptions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dose_time", sa.Time(), nullable=False),
        sa.Column("days_mask", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("days_mask BETWEEN 1 AND 127", name="ck_schedules_days_mask"),
    )
    op.create_index(
        "ix_prescription_schedules_prescription_id", "prescription_schedules", ["prescription_id"]
    )

    op.create_table(
        "dose_logs",
        sa.Column("id", UUID, primary_key=True),
        sa.Column(
            "prescription_id",
            UUID,
            sa.ForeignKey("prescriptions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("schedule_id", UUID, nullable=False),
        sa.Column("client_event_id", UUID, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.UniqueConstraint("client_event_id", name="uq_dose_logs_client_event_id"),
        sa.UniqueConstraint(
            "prescription_id", "schedule_id", "scheduled_for", name="uq_dose_logs_slot"
        ),
        sa.CheckConstraint("status IN ('taken', 'skipped', 'missed')", name="ck_dose_logs_status"),
        sa.CheckConstraint("source IN ('app', 'dispenser')", name="ck_dose_logs_source"),
    )

    # Supabase expone `public` por PostgREST: RLS sin políticas bloquea el acceso con anon key.
    # El backend conecta como `postgres` (BYPASSRLS), así que no se ve afectado.
    for table in RLS_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.execute("ALTER TABLE alembic_version DISABLE ROW LEVEL SECURITY")
    op.drop_table("dose_logs")
    op.drop_index("ix_prescription_schedules_prescription_id", table_name="prescription_schedules")
    op.drop_table("prescription_schedules")
    op.drop_index("ix_prescriptions_patient_id", table_name="prescriptions")
    op.drop_table("prescriptions")