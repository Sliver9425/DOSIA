from datetime import datetime
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.contexts.assistant.domain.knowledge import EMBEDDING_DIMENSIONS
from app.core.database import Base


class InteractionDocumentRow(Base):
    __tablename__ = "interaction_documents"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('severe', 'moderate', 'minor')",
            name="ck_interaction_documents_severity",
        ),
        UniqueConstraint("content_hash", name="uq_interaction_documents_content_hash"),
        Index(
            "ix_interaction_documents_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    drugs: Mapped[list[str]] = mapped_column(ARRAY(String(80)))
    severity: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(200))
    content_hash: Mapped[str] = mapped_column(String(64))
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())