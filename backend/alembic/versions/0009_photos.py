"""fotos de recetas y cajas de medicamentos (los archivos viven en Backblaze B2)

Revision ID: 0009
Revises: 0008
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "photos",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("patient_id", UUID, nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("storage_key", sa.String(200), nullable=False),
        sa.Column("content_type", sa.String(32), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('prescription', 'box')", name="ck_photos_kind"),
        sa.UniqueConstraint("storage_key", name="uq_photos_storage_key"),
    )
    op.create_index("ix_photos_patient_id", "photos", ["patient_id"])
    op.create_table(
        "photo_links",
        sa.Column(
            "photo_id", UUID, sa.ForeignKey("photos.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("prescription_id", UUID, nullable=False),
        sa.PrimaryKeyConstraint("photo_id", "prescription_id"),
    )
    op.create_index("ix_photo_links_prescription_id", "photo_links", ["prescription_id"])
    for table in ("photos", "photo_links"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_photo_links_prescription_id", table_name="photo_links")
    op.drop_table("photo_links")
    op.drop_index("ix_photos_patient_id", table_name="photos")
    op.drop_table("photos")