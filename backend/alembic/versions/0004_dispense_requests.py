"""órdenes de dispensado: seguimiento de cada dosis enviada al pastillero

Revision ID: 0004
Revises: 0003
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
OPEN_STATUSES = "status IN ('requested', 'dispensed', 'taken')"


def upgrade() -> None:
    op.create_table(
        "dispense_requests",
        sa.Column("id", UUID, primary_key=True),
        sa.Column(
            "device_id",
            sa.String(64),
            sa.ForeignKey("dispensers.device_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("owner_id", UUID, nullable=False),
        sa.Column("prescription_id", UUID, nullable=False),
        sa.Column("schedule_id", UUID, nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pills", sa.SmallInteger(), nullable=False),
        sa.Column("compartment", sa.SmallInteger(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("taken_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('requested', 'dispensed', 'taken', 'jammed', 'failed')",
            name="ck_dispense_requests_status",
        ),
    )
    # Una franja solo puede tener una orden abierta; tras un atasco o un fallo se puede reintentar
    op.create_index(
        "uq_dispense_requests_open_slot",
        "dispense_requests",
        ["prescription_id", "schedule_id", "scheduled_for"],
        unique=True,
        postgresql_where=sa.text(OPEN_STATUSES),
    )
    op.execute("ALTER TABLE dispense_requests ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("uq_dispense_requests_open_slot", table_name="dispense_requests")
    op.drop_table("dispense_requests")