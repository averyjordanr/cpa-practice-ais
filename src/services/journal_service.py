"""Journal Entry Service - Core accounting operations."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional, Tuple

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from src.models.entity import Entity
from src.models.chart_of_accounts import Account
from src.models.period import FiscalPeriod, PeriodStatus
from src.models.journal import JournalEntry, JournalEntryLine, EntryType, EntryStatus


class JournalServiceError(Exception):
    """Base exception for journal service errors."""

    pass


class UnbalancedEntryError(JournalServiceError):
    """Raised when journal entry debits don't equal credits."""

    pass


class ClosedPeriodError(JournalServiceError):
    """Raised when attempting to post to a closed period."""

    pass


class InvalidAccountError(JournalServiceError):
    """Raised when posting to an invalid account."""

    pass


class JournalService:
    """Service for managing journal entries with accounting integrity."""

    def __init__(self, db: Session):
        self.db = db

    def get_next_entry_number(self, entity_id: uuid.UUID) -> str:
        """Generate the next sequential entry number for an entity."""
        entity = self.db.get(Entity, entity_id)
        if not entity:
            raise JournalServiceError(f"Entity {entity_id} not found")

        # Get max entry number
        result = self.db.execute(
            select(func.max(JournalEntry.entry_number)).where(
                JournalEntry.entity_id == entity_id
            )
        ).scalar()

        if result:
            # Extract numeric portion and increment
            try:
                num = int(result.split("-")[-1])
                next_num = num + 1
            except (ValueError, IndexError):
                next_num = 1
        else:
            next_num = 1

        return f"{entity.code}-JE-{next_num:06d}"

    def find_period_for_date(
        self, entity_id: uuid.UUID, entry_date: date
    ) -> Optional[FiscalPeriod]:
        """Find the fiscal period containing the given date."""
        return self.db.execute(
            select(FiscalPeriod).where(
                FiscalPeriod.entity_id == entity_id,
                FiscalPeriod.start_date <= entry_date,
                FiscalPeriod.end_date >= entry_date,
            )
        ).scalar_one_or_none()

    def validate_account(self, account: Account) -> None:
        """Validate that an account can receive postings."""
        if account.is_header:
            raise InvalidAccountError(
                f"Cannot post to header account: {account.account_number}"
            )
        if not account.is_active:
            raise InvalidAccountError(
                f"Cannot post to inactive account: {account.account_number}"
            )

    def create_entry(
        self,
        entity_id: uuid.UUID,
        entry_date: date,
        description: str,
        lines: List[Tuple[uuid.UUID, Decimal, Decimal, Optional[str]]],
        entry_type: EntryType = EntryType.STANDARD,
        source: str = "manual",
        auto_post: bool = False,
    ) -> JournalEntry:
        """
        Create a new journal entry with lines.

        Args:
            entity_id: The entity to create the entry for
            entry_date: Date of the entry
            description: Entry description
            lines: List of (account_id, debit, credit, memo) tuples
            entry_type: Type of entry (standard, adjusting, etc.)
            source: Source of the entry (manual, system, scenario)
            auto_post: Whether to automatically post the entry

        Returns:
            The created JournalEntry

        Raises:
            JournalServiceError: If entity not found
            ClosedPeriodError: If period is closed
            InvalidAccountError: If posting to invalid account
            UnbalancedEntryError: If debits != credits
        """
        # Find period
        period = self.find_period_for_date(entity_id, entry_date)
        if not period:
            raise JournalServiceError(
                f"No fiscal period found for date {entry_date}"
            )

        # Create entry
        entry = JournalEntry(
            entity_id=entity_id,
            period_id=period.id,
            entry_number=self.get_next_entry_number(entity_id),
            entry_date=entry_date,
            description=description,
            entry_type=entry_type,
            source=source,
            status=EntryStatus.DRAFT,
        )
        self.db.add(entry)

        # Add lines
        total_debits = Decimal("0")
        total_credits = Decimal("0")

        for i, (account_id, debit, credit, memo) in enumerate(lines, 1):
            account = self.db.get(Account, account_id)
            if not account:
                raise InvalidAccountError(f"Account {account_id} not found")

            self.validate_account(account)

            line = JournalEntryLine(
                journal_entry=entry,
                account_id=account_id,
                debit=debit,
                credit=credit,
                memo=memo,
                line_number=i,
            )
            self.db.add(line)
            entry.lines.append(line)

            total_debits += debit
            total_credits += credit

        # Validate balance
        if total_debits != total_credits:
            raise UnbalancedEntryError(
                f"Entry is unbalanced: debits ({total_debits}) != credits ({total_credits})"
            )

        self.db.flush()

        # Auto-post if requested
        if auto_post:
            self.post_entry(entry.id)

        return entry

    def post_entry(self, entry_id: uuid.UUID, posted_by: str = "system") -> JournalEntry:
        """
        Post a draft journal entry.

        Args:
            entry_id: ID of the entry to post
            posted_by: User/system posting the entry

        Returns:
            The posted JournalEntry

        Raises:
            JournalServiceError: If entry not found or already posted
            ClosedPeriodError: If period is closed
            UnbalancedEntryError: If entry is unbalanced
        """
        entry = self.db.get(JournalEntry, entry_id)
        if not entry:
            raise JournalServiceError(f"Entry {entry_id} not found")

        if entry.status == EntryStatus.POSTED:
            raise JournalServiceError("Entry is already posted")

        if entry.status == EntryStatus.REVERSED:
            raise JournalServiceError("Cannot post a reversed entry")

        # Check period status
        if not entry.period.is_open:
            raise ClosedPeriodError(
                f"Cannot post to {entry.period.status.value} period: {entry.period.period_name}"
            )

        # Validate balance
        if not entry.is_balanced:
            raise UnbalancedEntryError(
                f"Entry is unbalanced: debits ({entry.total_debits}) != credits ({entry.total_credits})"
            )

        # Post the entry
        entry.status = EntryStatus.POSTED
        entry.posted_at = datetime.utcnow()
        entry.posted_by = posted_by

        self.db.flush()
        return entry

    def reverse_entry(
        self,
        entry_id: uuid.UUID,
        reversal_date: Optional[date] = None,
        posted_by: str = "system",
    ) -> JournalEntry:
        """
        Create a reversing entry for a posted journal entry.

        Args:
            entry_id: ID of the entry to reverse
            reversal_date: Date for the reversing entry (defaults to original date)
            posted_by: User/system creating the reversal

        Returns:
            The new reversing JournalEntry

        Raises:
            JournalServiceError: If entry not found or not posted
        """
        original = self.db.get(JournalEntry, entry_id)
        if not original:
            raise JournalServiceError(f"Entry {entry_id} not found")

        if original.status != EntryStatus.POSTED:
            raise JournalServiceError("Can only reverse posted entries")

        if original.reversed_by_id:
            raise JournalServiceError("Entry has already been reversed")

        # Use original date if not specified
        if reversal_date is None:
            reversal_date = original.entry_date

        # Create reversed lines (swap debits and credits)
        reversed_lines = [
            (line.account_id, line.credit, line.debit, f"Reversal: {line.memo or ''}")
            for line in original.lines
        ]

        # Create the reversing entry
        reversal = self.create_entry(
            entity_id=original.entity_id,
            entry_date=reversal_date,
            description=f"Reversal of {original.entry_number}: {original.description}",
            lines=reversed_lines,
            entry_type=EntryType.REVERSING,
            source="system",
            auto_post=True,
        )

        # Link the entries
        reversal.reverses_id = original.id
        original.reversed_by_id = reversal.id
        original.status = EntryStatus.REVERSED

        self.db.flush()
        return reversal

    def get_account_balance(
        self,
        account_id: uuid.UUID,
        as_of_date: Optional[date] = None,
    ) -> Decimal:
        """
        Calculate the balance of an account as of a given date.

        Args:
            account_id: The account to get balance for
            as_of_date: Calculate balance as of this date (defaults to today)

        Returns:
            The account balance (positive for normal balance, negative otherwise)
        """
        account = self.db.get(Account, account_id)
        if not account:
            raise InvalidAccountError(f"Account {account_id} not found")

        if as_of_date is None:
            as_of_date = date.today()

        # Sum debits and credits from posted entries
        result = self.db.execute(
            select(
                func.coalesce(func.sum(JournalEntryLine.debit), 0),
                func.coalesce(func.sum(JournalEntryLine.credit), 0),
            )
            .join(JournalEntry)
            .where(
                JournalEntryLine.account_id == account_id,
                JournalEntry.status == EntryStatus.POSTED,
                JournalEntry.entry_date <= as_of_date,
            )
        ).one()

        total_debits = Decimal(str(result[0]))
        total_credits = Decimal(str(result[1]))

        # Return balance based on normal balance
        if account.normal_balance.value == "debit":
            return total_debits - total_credits
        else:
            return total_credits - total_debits

    def get_trial_balance(
        self,
        entity_id: uuid.UUID,
        as_of_date: Optional[date] = None,
    ) -> List[dict]:
        """
        Generate a trial balance for an entity.

        Args:
            entity_id: The entity to generate trial balance for
            as_of_date: As of this date (defaults to today)

        Returns:
            List of account balances with debits and credits
        """
        if as_of_date is None:
            as_of_date = date.today()

        # Get all active, non-header accounts
        accounts = self.db.execute(
            select(Account)
            .where(
                Account.entity_id == entity_id,
                Account.is_active == True,
                Account.is_header == False,
            )
            .order_by(Account.account_number)
        ).scalars().all()

        trial_balance = []

        for account in accounts:
            balance = self.get_account_balance(account.id, as_of_date)

            if balance != 0:
                trial_balance.append({
                    "account_number": account.account_number,
                    "account_name": account.name,
                    "account_type": account.account_type.value,
                    "debit": balance if account.normal_balance.value == "debit" else Decimal("0"),
                    "credit": abs(balance) if account.normal_balance.value == "credit" else Decimal("0"),
                    "balance": balance,
                })

        return trial_balance
