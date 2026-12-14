"""muestras de telemetría de los pastilleros

Revision ID: 0005
Revises: 0004
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "telemetry_samples",
        sa.Column(
            "device_id",
            sa.String(64),
            sa.ForeignKey("dispensers.device_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("battery_percent", sa.SmallInteger(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.PrimaryKeyConstraint("device_id", "recorded_at"),
        sa.CheckConstraint(
            "battery_percent BETWEEN 0 AND 100", name="ck_telemetry_samples_battery"
        ),
        sa.CheckConstraint(
            "state IN ('idle', 'dispensing', 'jammed')", name="ck_telemetry_samples_state"
        ),
    )
    # La purga filtra solo por fecha
    op.create_index("ix_telemetry_samples_recorded_at", "telemetry_samples", ["recorded_at"])
    op.execute("ALTER TABLE telemetry_samples ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_telemetry_samples_recorded_at", table_name="telemetry_samples")
    op.drop_table("telemetry_samples")