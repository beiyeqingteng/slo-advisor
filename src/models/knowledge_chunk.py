import enum
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, Column, DateTime, Enum, Index, String, Text, func
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base
from src.config import settings


class DocumentType(str, enum.Enum):
    RUNBOOK = "runbook"
    SLO_TEMPLATE = "slo_template"
    INCIDENT = "incident"


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    document_type: Mapped[DocumentType] = mapped_column(Enum(DocumentType), nullable=False)
    source_name: Mapped[str] = mapped_column(String(500), nullable=False)
    section_title: Mapped[str | None] = mapped_column(String(500))
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    service_tags = Column(ARRAY(String), default=[])
    tier: Mapped[str | None] = mapped_column(String(50))
    embedding = Column(Vector(settings.embedding_dimensions))
    tsv = Column(TSVECTOR)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index("ix_knowledge_chunks_embedding", "embedding", postgresql_using="ivfflat"),
        Index("ix_knowledge_chunks_tsv", "tsv", postgresql_using="gin"),
    )
