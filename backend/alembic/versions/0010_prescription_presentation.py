"""nombre sencillo, propósito y color por receta

Revision ID: 0010
Revises: 0009
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLORS = "'white', 'yellow', 'orange', 'red', 'pink', 'purple', 'blue', 'green', 'brown', 'gray'"


def upgrade() -> None:
    op.add_column("prescriptions", sa.Column("nickname", sa.String(40), nullable=True))
    op.add_column("prescriptions", sa.Column("purpose", sa.String(80), nullable=True))
    op.add_column("prescriptions", sa.Column("color", sa.String(16), nullable=True))
    op.create_check_constraint(
        "ck_prescriptions_color", "prescriptions", f"color IS NULL OR color IN ({COLORS})"
    )


def downgrade() -> None:
    op.drop_constraint("ck_prescriptions_color", "prescriptions", type_="check")
    op.drop_column("prescriptions", "color")
    op.drop_column("prescriptions", "purpose")
    op.drop_column("prescriptions", "nickname")