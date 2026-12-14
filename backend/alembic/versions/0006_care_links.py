"""vínculos cuidador-paciente e invitaciones

Revision ID: 0006
Revises: 0005
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "care_invitations",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("patient_id", UUID, nullable=False),
        sa.Column("patient_name", sa.String(60), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("code_hash", name="uq_care_invitations_code_hash"),
    )
    op.create_index("ix_care_invitations_patient_id", "care_invitations", ["patient_id"])

    op.create_table(
        "care_links",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("patient_id", UUID, nullable=False),
        sa.Column("caregiver_id", UUID, nullable=False),
        sa.Column("patient_name", sa.String(60), nullable=False),
        sa.Column("caregiver_name", sa.String(60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Un solo vínculo activo por pareja; tras una baja se puede volver a vincular
    op.create_index(
        "uq_care_links_active",
        "care_links",
        ["patient_id", "caregiver_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index("ix_care_links_caregiver_id", "care_links", ["caregiver_id"])

    for table in ("care_invitations", "care_links"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_care_links_caregiver_id", table_name="care_links")
    op.drop_index("uq_care_links_active", table_name="care_links")
    op.drop_table("care_links")
    op.drop_index("ix_care_invitations_patient_id", table_name="care_invitations")
    op.drop_table("care_invitations")