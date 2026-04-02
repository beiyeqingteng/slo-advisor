import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class CallType(str, enum.Enum):
    SYNC = "SYNC"
    ASYNC = "ASYNC"
    BATCH = "BATCH"


class Criticality(str, enum.Enum):
    HARD = "HARD"
    SOFT = "SOFT"


class EdgeStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"


class Edge(Base):
    __tablename__ = "edges"
    __table_args__ = (UniqueConstraint("from_id", "to_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    from_id: Mapped[int] = mapped_column(ForeignKey("services.id"), nullable=False)
    to_id: Mapped[int] = mapped_column(ForeignKey("services.id"), nullable=False)
    call_type: Mapped[CallType] = mapped_column(Enum(CallType), nullable=False)
    criticality: Mapped[Criticality] = mapped_column(Enum(Criticality), nullable=False)
    status: Mapped[EdgeStatus] = mapped_column(Enum(EdgeStatus), nullable=False, default=EdgeStatus.CONFIRMED)
    confirmed_by: Mapped[str | None] = mapped_column(String, nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
