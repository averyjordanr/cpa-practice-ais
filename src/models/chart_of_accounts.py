"""Chart of Accounts model."""

import uuid
from datetime import datetime
from enum import Enum as PyEnum
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import String, Boolean, ForeignKey, Enum, DateTime, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from src.database import Base

if TYPE_CHECKING:
    from src.models.entity import Entity
    from src.models.journal import JournalEntryLine


class AccountType(str, PyEnum):
    """Standard accounting account types."""

    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    REVENUE = "revenue"
    EXPENSE = "expense"


class NormalBalance(str, PyEnum):
    """Normal balance side for accounts."""

    DEBIT = "debit"
    CREDIT = "credit"


# Mapping of account types to their normal balance
ACCOUNT_TYPE_NORMAL_BALANCE = {
    AccountType.ASSET: NormalBalance.DEBIT,
    AccountType.EXPENSE: NormalBalance.DEBIT,
    AccountType.LIABILITY: NormalBalance.CREDIT,
    AccountType.EQUITY: NormalBalance.CREDIT,
    AccountType.REVENUE: NormalBalance.CREDIT,
}


class Account(Base):
    """Chart of accounts entry."""

    __tablename__ = "chart_of_accounts"
    __table_args__ = (
        UniqueConstraint("entity_id", "account_number", name="uq_entity_account"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    account_number: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    account_type: Mapped[AccountType] = mapped_column(
        Enum(AccountType, name="account_type", create_type=False), nullable=False
    )
    normal_balance: Mapped[NormalBalance] = mapped_column(
        Enum(NormalBalance, name="normal_balance", create_type=False), nullable=False
    )
    parent_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chart_of_accounts.id"), nullable=True
    )
    is_header: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fs_line_item: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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
    entity: Mapped["Entity"] = relationship("Entity", back_populates="accounts")
    parent_account: Mapped[Optional["Account"]] = relationship(
        "Account", remote_side=[id], back_populates="child_accounts"
    )
    child_accounts: Mapped[List["Account"]] = relationship(
        "Account", back_populates="parent_account"
    )
    journal_lines: Mapped[List["JournalEntryLine"]] = relationship(
        "JournalEntryLine", back_populates="account"
    )

    @classmethod
    def create(
        cls,
        entity_id: uuid.UUID,
        account_number: str,
        name: str,
        account_type: AccountType,
        is_header: bool = False,
        fs_line_item: Optional[str] = None,
        parent_account_id: Optional[uuid.UUID] = None,
        description: Optional[str] = None,
    ) -> "Account":
        """Factory method to create an account with proper normal balance."""
        return cls(
            entity_id=entity_id,
            account_number=account_number,
            name=name,
            account_type=account_type,
            normal_balance=ACCOUNT_TYPE_NORMAL_BALANCE[account_type],
            is_header=is_header,
            fs_line_item=fs_line_item,
            parent_account_id=parent_account_id,
            description=description,
        )

    def __repr__(self) -> str:
        return f"<Account(number='{self.account_number}', name='{self.name}')>"
