"""Tests for Journal Entry Service."""

import pytest
from datetime import date
from decimal import Decimal

from src.services.journal_service import (
    JournalService,
    UnbalancedEntryError,
    ClosedPeriodError,
    InvalidAccountError,
)
from src.models.journal import EntryType, EntryStatus
from src.models.period import PeriodStatus


class TestJournalService:
    """Test cases for JournalService."""

    def test_create_balanced_entry(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test creating a balanced journal entry."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]

        entry = service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 15),
            description="Cash sale",
            lines=[
                (cash.id, Decimal("1000.00"), Decimal("0.00"), "Cash received"),
                (revenue.id, Decimal("0.00"), Decimal("1000.00"), "Service revenue"),
            ],
            entry_type=EntryType.STANDARD,
        )

        assert entry is not None
        assert entry.status == EntryStatus.DRAFT
        assert len(entry.lines) == 2
        assert entry.is_balanced
        assert entry.total_debits == Decimal("1000.00")
        assert entry.total_credits == Decimal("1000.00")

    def test_unbalanced_entry_raises_error(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test that unbalanced entries raise an error."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]

        with pytest.raises(UnbalancedEntryError):
            service.create_entry(
                entity_id=sample_entity.id,
                entry_date=date(2024, 1, 15),
                description="Unbalanced entry",
                lines=[
                    (cash.id, Decimal("1000.00"), Decimal("0.00"), None),
                    (revenue.id, Decimal("0.00"), Decimal("500.00"), None),  # Unbalanced!
                ],
            )

    def test_post_entry(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test posting a draft entry."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]

        entry = service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 15),
            description="Cash sale",
            lines=[
                (cash.id, Decimal("500.00"), Decimal("0.00"), None),
                (revenue.id, Decimal("0.00"), Decimal("500.00"), None),
            ],
        )

        posted_entry = service.post_entry(entry.id, posted_by="test_user")

        assert posted_entry.status == EntryStatus.POSTED
        assert posted_entry.posted_at is not None
        assert posted_entry.posted_by == "test_user"

    def test_auto_post_entry(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test creating and auto-posting an entry."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]

        entry = service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 15),
            description="Auto-posted entry",
            lines=[
                (cash.id, Decimal("750.00"), Decimal("0.00"), None),
                (revenue.id, Decimal("0.00"), Decimal("750.00"), None),
            ],
            auto_post=True,
        )

        assert entry.status == EntryStatus.POSTED

    def test_post_to_closed_period_raises_error(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test that posting to a closed period raises an error."""
        service = JournalService(db_session)

        # Close the period
        sample_period.status = PeriodStatus.CLOSED
        db_session.flush()

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]

        # Create entry (should work)
        entry = service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 15),
            description="Entry for closed period",
            lines=[
                (cash.id, Decimal("100.00"), Decimal("0.00"), None),
                (revenue.id, Decimal("0.00"), Decimal("100.00"), None),
            ],
        )

        # Posting should fail
        with pytest.raises(ClosedPeriodError):
            service.post_entry(entry.id)

    def test_reverse_entry(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test reversing a posted entry."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]

        # Create and post original entry
        original = service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 15),
            description="Original entry",
            lines=[
                (cash.id, Decimal("2000.00"), Decimal("0.00"), None),
                (revenue.id, Decimal("0.00"), Decimal("2000.00"), None),
            ],
            auto_post=True,
        )

        # Reverse it
        reversal = service.reverse_entry(original.id)

        assert reversal.entry_type == EntryType.REVERSING
        assert reversal.status == EntryStatus.POSTED
        assert reversal.reverses_id == original.id
        assert original.status == EntryStatus.REVERSED

        # Check amounts are swapped
        original_line = original.lines[0]
        reversal_line = next(
            line for line in reversal.lines if line.account_id == original_line.account_id
        )
        assert reversal_line.debit == original_line.credit
        assert reversal_line.credit == original_line.debit

    def test_get_account_balance(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test calculating account balance."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]
        expense = sample_accounts["5000"]

        # Post some entries
        service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 10),
            description="Sale 1",
            lines=[
                (cash.id, Decimal("1000.00"), Decimal("0.00"), None),
                (revenue.id, Decimal("0.00"), Decimal("1000.00"), None),
            ],
            auto_post=True,
        )

        service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 15),
            description="Expense",
            lines=[
                (expense.id, Decimal("300.00"), Decimal("0.00"), None),
                (cash.id, Decimal("0.00"), Decimal("300.00"), None),
            ],
            auto_post=True,
        )

        # Check balances
        cash_balance = service.get_account_balance(cash.id, date(2024, 1, 31))
        revenue_balance = service.get_account_balance(revenue.id, date(2024, 1, 31))
        expense_balance = service.get_account_balance(expense.id, date(2024, 1, 31))

        assert cash_balance == Decimal("700.00")  # 1000 - 300
        assert revenue_balance == Decimal("1000.00")
        assert expense_balance == Decimal("300.00")

    def test_trial_balance(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test generating trial balance."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        equity = sample_accounts["3000"]
        revenue = sample_accounts["4000"]

        # Opening balance - issue stock
        service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 1),
            description="Issue common stock",
            lines=[
                (cash.id, Decimal("5000.00"), Decimal("0.00"), None),
                (equity.id, Decimal("0.00"), Decimal("5000.00"), None),
            ],
            auto_post=True,
        )

        # Revenue
        service.create_entry(
            entity_id=sample_entity.id,
            entry_date=date(2024, 1, 15),
            description="Revenue",
            lines=[
                (cash.id, Decimal("2000.00"), Decimal("0.00"), None),
                (revenue.id, Decimal("0.00"), Decimal("2000.00"), None),
            ],
            auto_post=True,
        )

        trial_balance = service.get_trial_balance(sample_entity.id, date(2024, 1, 31))

        assert len(trial_balance) == 3  # Cash, Equity, Revenue

        total_debits = sum(tb["debit"] for tb in trial_balance)
        total_credits = sum(tb["credit"] for tb in trial_balance)

        assert total_debits == total_credits

    def test_entry_number_generation(self, db_session, sample_entity, sample_accounts, sample_period):
        """Test that entry numbers are generated sequentially."""
        service = JournalService(db_session)

        cash = sample_accounts["1000"]
        revenue = sample_accounts["4000"]

        entries = []
        for i in range(3):
            entry = service.create_entry(
                entity_id=sample_entity.id,
                entry_date=date(2024, 1, 15),
                description=f"Entry {i + 1}",
                lines=[
                    (cash.id, Decimal("100.00"), Decimal("0.00"), None),
                    (revenue.id, Decimal("0.00"), Decimal("100.00"), None),
                ],
            )
            entries.append(entry)

        # Entry numbers should be sequential
        assert entries[0].entry_number == "TEST-JE-000001"
        assert entries[1].entry_number == "TEST-JE-000002"
        assert entries[2].entry_number == "TEST-JE-000003"
