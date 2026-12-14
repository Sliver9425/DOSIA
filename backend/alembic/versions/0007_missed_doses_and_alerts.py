"""tomas perdidas (origen system, monitored_since) y alertas

Revision ID: 0007
Revises: 0006
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "prescriptions", sa.Column("monitored_since", sa.DateTime(timezone=True), nullable=True)
    )
    op.execute("UPDATE prescriptions SET monitored_since = created_at")
    op.drop_constraint("ck_dose_logs_source", "dose_logs", type_="check")
    op.create_check_constraint(
        "ck_dose_logs_source", "dose_logs", "source IN ('app', 'dispenser', 'system')"
    )

    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.CheckConstraint("kind IN ('dose_missed')", name="ck_alerts_kind"),
    )
    op.create_index("ix_alerts_patient_created", "alerts", ["patient_id", "created_at"])
    op.execute("ALTER TABLE alerts ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_alerts_patient_created", table_name="alerts")
    op.drop_table("alerts")
    op.execute("DELETE FROM dose_logs WHERE source = 'system'")
    op.drop_constraint("ck_dose_logs_source", "dose_logs", type_="check")
    op.create_check_constraint("ck_dose_logs_source", "dose_logs", "source IN ('app', 'dispenser')")
    op.drop_column("prescriptions", "monitored_since")