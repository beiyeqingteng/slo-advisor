import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base
from src.models.slo_target import MetricUnit


class MetricName(str, enum.Enum):
    P50_LATENCY = "P50_LATENCY"
    P95_LATENCY = "P95_LATENCY"
    P99_LATENCY = "P99_LATENCY"
    ERROR_RATE = "ERROR_RATE"
    THROUGHPUT = "THROUGHPUT"
    AVAILABILITY = "AVAILABILITY"


class Metric(Base):
    __tablename__ = "metrics"
    __table_args__ = (
        Index("ix_metrics_service_type_ts", "service_id", "metric_type", "timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metric_type: Mapped[MetricName] = mapped_column(Enum(MetricName), nullable=False)
    value: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    unit: Mapped[MetricUnit] = mapped_column(Enum(MetricUnit), nullable=False)
