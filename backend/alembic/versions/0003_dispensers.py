"""registro de pastilleros: dueño y credencial

Revision ID: 0003
Revises: 0002
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dispensers",
        sa.Column("device_id", sa.String(64), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("credential_hash", sa.String(64), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_dispensers_owner_id", "dispensers", ["owner_id"])
    # Contiene hashes de credenciales: bloquear el acceso por PostgREST con la anon key
    op.execute("ALTER TABLE dispensers ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_dispensers_owner_id", table_name="dispensers")
    op.drop_table("dispensers")