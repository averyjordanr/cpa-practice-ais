"""Journal Entry models."""

import uuid
from datetime import datetime, date
from decimal import Decimal
from enum import Enum as PyEnum
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import (
    String,
    Date,
    Text,
    Integer,
    ForeignKey,
    Enum,
    DateTime,
    Numeric,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from sqlalchemy.dialects.postgresql import UUID

from src.database import Base

if TYPE_CHECKING:
    from src.models.entity import Entity
    from src.models.period import FiscalPeriod
    from src.models.chart_of_accounts import Account


class EntryType(str, PyEnum):
    """Types of journal entries."""

    STANDARD = "standard"
    ADJUSTING = "adjusting"
    CLOSING = "closing"
    REVERSING = "reversing"
    ELIMINATING = "eliminating"


class EntryStatus(str, PyEnum):
    """Status of a journal entry."""

    DRAFT = "draft"
    POSTED = "posted"
    REVERSED = "reversed"


class JournalEntry(Base):
    """Journal entry header."""

    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint("entity_id", "entry_number", name="uq_entity_entry_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    period_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fiscal_periods.id"), nullable=False
    )
    entry_number: Mapped[str] = mapped_column(String(50), nullable=False)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entry_type: Mapped[EntryType] = mapped_column(
        Enum(EntryType, name="entry_type", create_type=False),
        nullable=False,
        default=EntryType.STANDARD,
    )
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="manual")
    status: Mapped[EntryStatus] = mapped_column(
        Enum(EntryStatus, name="entry_status", create_type=False),
        nullable=False,
        default=EntryStatus.DRAFT,
    )
    posted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    posted_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reversed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("journal_entries.id"), nullable=True
    )
    reverses_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("journal_entries.id"), nullable=True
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
    entity: Mapped["Entity"] = relationship("Entity", back_populates="journal_entries")
    period: Mapped["FiscalPeriod"] = relationship(
        "FiscalPeriod", back_populates="journal_entries"
    )
    lines: Mapped[List["JournalEntryLine"]] = relationship(
        "JournalEntryLine",
        back_populates="journal_entry",
        cascade="all, delete-orphan",
        order_by="JournalEntryLine.line_number",
    )
    reversed_by: Mapped[Optional["JournalEntry"]] = relationship(
        "JournalEntry",
        remote_side=[id],
        foreign_keys=[reversed_by_id],
        post_update=True,
    )
    reverses: Mapped[Optional["JournalEntry"]] = relationship(
        "JournalEntry",
        remote_side=[id],
        foreign_keys=[reverses_id],
        post_update=True,
    )

    @property
    def total_debits(self) -> Decimal:
        """Sum of all debit amounts."""
        return sum((line.debit for line in self.lines), Decimal("0"))

    @property
    def total_credits(self) -> Decimal:
        """Sum of all credit amounts."""
        return sum((line.credit for line in self.lines), Decimal("0"))

    @property
    def is_balanced(self) -> bool:
        """Check if debits equal credits."""
        return self.total_debits == self.total_credits

    @property
    def is_posted(self) -> bool:
        """Check if entry is posted."""
        return self.status == EntryStatus.POSTED

    def validate_balance(self) -> None:
        """Raise exception if entry is not balanced."""
        if not self.is_balanced:
            raise ValueError(
                f"Journal entry is unbalanced: "
                f"debits ({self.total_debits}) != credits ({self.total_credits})"
            )

    def add_line(
        self,
        account: "Account",
        debit: Decimal = Decimal("0"),
        credit: Decimal = Decimal("0"),
        memo: Optional[str] = None,
    ) -> "JournalEntryLine":
        """Add a line to the journal entry."""
        if self.is_posted:
            raise ValueError("Cannot add lines to a posted entry")

        line_number = len(self.lines) + 1
        line = JournalEntryLine(
            journal_entry=self,
            account=account,
            debit=debit,
            credit=credit,
            memo=memo,
            line_number=line_number,
        )
        self.lines.append(line)
        return line

    def __repr__(self) -> str:
        return f"<JournalEntry(number='{self.entry_number}', status='{self.status.value}')>"


class JournalEntryLine(Base):
    """Individual line in a journal entry (debit or credit)."""

    __tablename__ = "journal_entry_lines"
    __table_args__ = (
        CheckConstraint("debit >= 0", name="ck_debit_positive"),
        CheckConstraint("credit >= 0", name="ck_credit_positive"),
        CheckConstraint("debit = 0 OR credit = 0", name="ck_debit_or_credit"),
        CheckConstraint("debit > 0 OR credit > 0", name="ck_has_amount"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    journal_entry_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("journal_entries.id", ondelete="CASCADE"),
        nullable=False,
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chart_of_accounts.id"), nullable=False
    )
    debit: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), nullable=False, default=Decimal("0")
    )
    credit: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), nullable=False, default=Decimal("0")
    )
    memo: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    journal_entry: Mapped["JournalEntry"] = relationship(
        "JournalEntry", back_populates="lines"
    )
    account: Mapped["Account"] = relationship("Account", back_populates="journal_lines")

    @validates("debit", "credit")
    def validate_amounts(self, key: str, value: Decimal) -> Decimal:
        """Ensure amounts are non-negative."""
        if value < 0:
            raise ValueError(f"{key} amount cannot be negative")
        return value

    @property
    def amount(self) -> Decimal:
        """Return the non-zero amount (debit or credit)."""
        return self.debit if self.debit > 0 else self.credit

    @property
    def is_debit(self) -> bool:
        """Check if this is a debit line."""
        return self.debit > 0

    def __repr__(self) -> str:
        side = "DR" if self.is_debit else "CR"
        return f"<JournalEntryLine({side} {self.amount})>"
