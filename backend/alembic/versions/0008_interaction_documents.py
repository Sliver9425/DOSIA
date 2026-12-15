"""base de conocimiento de interacciones con embeddings (pgvector)

Revision ID: 0008
Revises: 0007
"""
from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "interaction_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("drugs", postgresql.ARRAY(sa.String(80)), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("embedding", Vector(768), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.CheckConstraint(
            "severity IN ('severe', 'moderate', 'minor')",
            name="ck_interaction_documents_severity",
        ),
        sa.UniqueConstraint("content_hash", name="uq_interaction_documents_content_hash"),
    )
    op.create_index(
        "ix_interaction_documents_embedding",
        "interaction_documents",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.execute("ALTER TABLE interaction_documents ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_interaction_documents_embedding", table_name="interaction_documents")
    op.drop_table("interaction_documents")