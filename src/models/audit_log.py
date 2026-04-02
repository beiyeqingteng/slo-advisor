from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    recommendation_id: Mapped[str | None] = mapped_column(String(100))
    slo_before: Mapped[list | None] = mapped_column(JSONB)
    slo_after: Mapped[list | None] = mapped_column(JSONB)
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
