from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), nullable=False, unique=True)
    recommendation_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    data_window: Mapped[str] = mapped_column(String(100), nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)
    targets: Mapped[dict] = mapped_column(JSONB, nullable=False)
    constraint_envelope: Mapped[dict] = mapped_column(JSONB, nullable=False)
    error_budget: Mapped[dict] = mapped_column(JSONB, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    data_sources: Mapped[list] = mapped_column(JSONB, nullable=False, default=[])
    flags: Mapped[list] = mapped_column(JSONB, nullable=False, default=[])
    alternatives: Mapped[list] = mapped_column(JSONB, nullable=False, default=[])
