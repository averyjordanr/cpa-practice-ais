"""Fiscal Period model."""

import uuid
from datetime import datetime, date
from enum import Enum as PyEnum
from typing import List, TYPE_CHECKING

from sqlalchemy import String, Date, ForeignKey, Enum, DateTime, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from src.database import Base

if TYPE_CHECKING:
    from src.models.entity import Entity
    from src.models.journal import JournalEntry


class PeriodStatus(str, PyEnum):
    """Status of a fiscal period."""

    OPEN = "open"
    CLOSED = "closed"
    LOCKED = "locked"


class PeriodType(str, PyEnum):
    """Type of fiscal period."""

    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


class FiscalPeriod(Base):
    """Fiscal accounting period."""

    __tablename__ = "fiscal_periods"
    __table_args__ = (
        UniqueConstraint("entity_id", "start_date", "end_date", name="uq_entity_period"),
        CheckConstraint("end_date >= start_date", name="ck_period_dates"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    period_name: Mapped[str] = mapped_column(String(50), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[PeriodStatus] = mapped_column(
        Enum(PeriodStatus, name="period_status", create_type=False),
        nullable=False,
        default=PeriodStatus.OPEN,
    )
    period_type: Mapped[PeriodType] = mapped_column(
        Enum(PeriodType, name="period_type", create_type=False),
        nullable=False,
        default=PeriodType.MONTH,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    entity: Mapped["Entity"] = relationship("Entity", back_populates="fiscal_periods")
    journal_entries: Mapped[List["JournalEntry"]] = relationship(
        "JournalEntry", back_populates="period"
    )

    @property
    def is_open(self) -> bool:
        """Check if period is open for posting."""
        return self.status == PeriodStatus.OPEN

    def close(self) -> None:
        """Close the period (no new postings, but can be reopened)."""
        if self.status == PeriodStatus.LOCKED:
            raise ValueError("Cannot close a locked period")
        self.status = PeriodStatus.CLOSED

    def lock(self) -> None:
        """Lock the period permanently."""
        self.status = PeriodStatus.LOCKED

    def reopen(self) -> None:
        """Reopen a closed period."""
        if self.status == PeriodStatus.LOCKED:
            raise ValueError("Cannot reopen a locked period")
        self.status = PeriodStatus.OPEN

    def __repr__(self) -> str:
        return f"<FiscalPeriod(name='{self.period_name}', status='{self.status.value}')>"
