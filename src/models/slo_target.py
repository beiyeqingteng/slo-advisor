import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class MetricType(str, enum.Enum):
    AVAILABILITY = "AVAILABILITY"
    P95_LATENCY = "P95_LATENCY"
    P99_LATENCY = "P99_LATENCY"
    ERROR_RATE = "ERROR_RATE"


class MetricUnit(str, enum.Enum):
    PERCENT = "PERCENT"
    MS = "MS"
    RPS = "RPS"


class ServiceSloTarget(Base):
    __tablename__ = "service_slo_targets"
    __table_args__ = (UniqueConstraint("service_id", "metric_type"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), nullable=False)
    version: Mapped[int] = mapped_column(nullable=False, default=1)
    metric_type: Mapped[MetricType] = mapped_column(Enum(MetricType), nullable=False)
    target: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    unit: Mapped[MetricUnit] = mapped_column(Enum(MetricUnit), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
