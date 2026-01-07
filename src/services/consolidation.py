"""Consolidation Service - Multi-entity consolidation operations."""

import uuid
from datetime import date
from decimal import Decimal
from typing import List, Dict, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.entity import Entity, EntityType
from src.models.chart_of_accounts import Account, AccountType
from src.models.journal import JournalEntry, EntryType, EntryStatus
from src.services.journal_service import JournalService


class ConsolidationError(Exception):
    """Base exception for consolidation errors."""

    pass


class ConsolidationService:
    """Service for multi-entity consolidation operations."""

    def __init__(self, db: Session):
        self.db = db
        self.journal_service = JournalService(db)

    def get_subsidiary_entities(self, parent_id: uuid.UUID) -> List[Entity]:
        """Get all subsidiaries of a parent entity."""
        return list(
            self.db.execute(
                select(Entity).where(
                    Entity.parent_entity_id == parent_id,
                    Entity.is_active == True,
                )
            ).scalars().all()
        )

    def get_or_create_elimination_entity(self, parent_id: uuid.UUID) -> Entity:
        """Get or create the elimination entity for a parent."""
        parent = self.db.get(Entity, parent_id)
        if not parent:
            raise ConsolidationError(f"Parent entity {parent_id} not found")

        # Look for existing elimination entity
        elim_entity = self.db.execute(
            select(Entity).where(
                Entity.parent_entity_id == parent_id,
                Entity.entity_type == EntityType.ELIMINATION,
            )
        ).scalar_one_or_none()

        if elim_entity:
            return elim_entity

        # Create new elimination entity
        elim_entity = Entity(
            code=f"{parent.code}-ELIM",
            name=f"{parent.name} - Eliminations",
            entity_type=EntityType.ELIMINATION,
            parent_entity_id=parent_id,
            fiscal_year_end_month=parent.fiscal_year_end_month,
        )
        self.db.add(elim_entity)
        self.db.flush()

        # Copy chart of accounts from parent
        self._copy_chart_of_accounts(parent_id, elim_entity.id)

        return elim_entity

    def _copy_chart_of_accounts(
        self, source_entity_id: uuid.UUID, target_entity_id: uuid.UUID
    ) -> None:
        """Copy chart of accounts from source to target entity."""
        source_accounts = self.db.execute(
            select(Account).where(Account.entity_id == source_entity_id)
        ).scalars().all()

        # Map old IDs to new IDs for parent relationships
        id_map: Dict[uuid.UUID, uuid.UUID] = {}

        # First pass: create accounts without parent relationships
        for source_acct in source_accounts:
            new_acct = Account(
                entity_id=target_entity_id,
                account_number=source_acct.account_number,
                name=source_acct.name,
                account_type=source_acct.account_type,
                normal_balance=source_acct.normal_balance,
                is_header=source_acct.is_header,
                is_active=source_acct.is_active,
                fs_line_item=source_acct.fs_line_item,
                description=source_acct.description,
            )
            self.db.add(new_acct)
            self.db.flush()
            id_map[source_acct.id] = new_acct.id

        # Second pass: set parent relationships
        for source_acct in source_accounts:
            if source_acct.parent_account_id:
                new_id = id_map[source_acct.id]
                new_parent_id = id_map.get(source_acct.parent_account_id)
                if new_parent_id:
                    new_acct = self.db.get(Account, new_id)
                    new_acct.parent_account_id = new_parent_id

        self.db.flush()

    def identify_intercompany_transactions(
        self,
        parent_id: uuid.UUID,
        as_of_date: date,
    ) -> List[Dict]:
        """
        Identify intercompany transactions that need elimination.

        This is a simplified implementation that identifies matching
        intercompany account balances between related entities.

        Returns:
            List of intercompany transaction pairs to eliminate
        """
        subsidiaries = self.get_subsidiary_entities(parent_id)
        entity_ids = [parent_id] + [s.id for s in subsidiaries]

        intercompany_items = []

        # Look for accounts with "intercompany" in the name
        for entity_id in entity_ids:
            accounts = self.db.execute(
                select(Account).where(
                    Account.entity_id == entity_id,
                    Account.name.ilike("%intercompany%"),
                    Account.is_active == True,
                    Account.is_header == False,
                )
            ).scalars().all()

            for account in accounts:
                balance = self.journal_service.get_account_balance(
                    account.id, as_of_date
                )
                if balance != 0:
                    intercompany_items.append({
                        "entity_id": entity_id,
                        "account_id": account.id,
                        "account_number": account.account_number,
                        "account_name": account.name,
                        "account_type": account.account_type.value,
                        "balance": balance,
                    })

        return intercompany_items

    def create_elimination_entry(
        self,
        parent_id: uuid.UUID,
        entry_date: date,
        lines: List[Tuple[str, Decimal, Decimal, Optional[str]]],
        description: str,
    ) -> JournalEntry:
        """
        Create an elimination journal entry.

        Args:
            parent_id: Parent entity ID
            entry_date: Date of the elimination entry
            lines: List of (account_number, debit, credit, memo) tuples
            description: Description of the elimination

        Returns:
            The created elimination JournalEntry
        """
        elim_entity = self.get_or_create_elimination_entity(parent_id)

        # Convert account numbers to IDs
        entry_lines = []
        for account_number, debit, credit, memo in lines:
            account = self.db.execute(
                select(Account).where(
                    Account.entity_id == elim_entity.id,
                    Account.account_number == account_number,
                )
            ).scalar_one_or_none()

            if not account:
                raise ConsolidationError(
                    f"Account {account_number} not found in elimination entity"
                )

            entry_lines.append((account.id, debit, credit, memo))

        return self.journal_service.create_entry(
            entity_id=elim_entity.id,
            entry_date=entry_date,
            description=description,
            lines=entry_lines,
            entry_type=EntryType.ELIMINATING,
            source="consolidation",
            auto_post=True,
        )

    def generate_consolidated_trial_balance(
        self,
        parent_id: uuid.UUID,
        as_of_date: Optional[date] = None,
    ) -> List[Dict]:
        """
        Generate a consolidated trial balance.

        Args:
            parent_id: Parent entity ID
            as_of_date: As of date (defaults to today)

        Returns:
            Consolidated trial balance with entity breakdown
        """
        if as_of_date is None:
            as_of_date = date.today()

        parent = self.db.get(Entity, parent_id)
        if not parent:
            raise ConsolidationError(f"Parent entity {parent_id} not found")

        subsidiaries = self.get_subsidiary_entities(parent_id)
        all_entities = [parent] + subsidiaries

        # Check for elimination entity
        elim_entity = self.db.execute(
            select(Entity).where(
                Entity.parent_entity_id == parent_id,
                Entity.entity_type == EntityType.ELIMINATION,
            )
        ).scalar_one_or_none()

        if elim_entity:
            all_entities.append(elim_entity)

        # Get trial balance for each entity
        entity_balances: Dict[str, Dict[str, Decimal]] = {}

        for entity in all_entities:
            tb = self.journal_service.get_trial_balance(entity.id, as_of_date)
            for item in tb:
                acct_num = item["account_number"]
                if acct_num not in entity_balances:
                    entity_balances[acct_num] = {
                        "account_number": acct_num,
                        "account_name": item["account_name"],
                        "account_type": item["account_type"],
                    }
                entity_balances[acct_num][entity.code] = item["balance"]

        # Calculate consolidated totals
        consolidated = []
        for acct_num, data in sorted(entity_balances.items()):
            total = sum(
                v for k, v in data.items()
                if k not in ["account_number", "account_name", "account_type"]
                and isinstance(v, Decimal)
            )
            data["consolidated"] = total
            consolidated.append(data)

        return consolidated

    def eliminate_investment_in_subsidiary(
        self,
        parent_id: uuid.UUID,
        subsidiary_id: uuid.UUID,
        entry_date: date,
        investment_account_number: str,
        equity_account_numbers: List[str],
        goodwill_account_number: Optional[str] = None,
    ) -> JournalEntry:
        """
        Create elimination entry for investment in subsidiary.

        This eliminates the parent's investment account against
        the subsidiary's equity accounts.

        Args:
            parent_id: Parent entity ID
            subsidiary_id: Subsidiary entity ID
            entry_date: Date of elimination
            investment_account_number: Parent's investment account
            equity_account_numbers: Subsidiary's equity accounts to eliminate
            goodwill_account_number: Goodwill account if applicable

        Returns:
            The elimination JournalEntry
        """
        # Get investment balance from parent
        parent_accounts = self.db.execute(
            select(Account).where(
                Account.entity_id == parent_id,
                Account.account_number == investment_account_number,
            )
        ).scalar_one_or_none()

        if not parent_accounts:
            raise ConsolidationError(
                f"Investment account {investment_account_number} not found"
            )

        investment_balance = self.journal_service.get_account_balance(
            parent_accounts.id, entry_date
        )

        # Get equity balances from subsidiary
        equity_total = Decimal("0")
        equity_lines = []

        for eq_acct_num in equity_account_numbers:
            sub_account = self.db.execute(
                select(Account).where(
                    Account.entity_id == subsidiary_id,
                    Account.account_number == eq_acct_num,
                )
            ).scalar_one_or_none()

            if sub_account:
                balance = self.journal_service.get_account_balance(
                    sub_account.id, entry_date
                )
                equity_total += balance
                # Debit to eliminate credit balance equity
                equity_lines.append(
                    (eq_acct_num, abs(balance), Decimal("0"), "Eliminate equity")
                )

        # Credit investment to eliminate debit balance
        lines = equity_lines + [
            (investment_account_number, Decimal("0"), investment_balance, "Eliminate investment")
        ]

        # Handle goodwill if investment > equity
        diff = investment_balance - equity_total
        if diff > 0 and goodwill_account_number:
            lines.insert(0, (goodwill_account_number, diff, Decimal("0"), "Goodwill"))

        return self.create_elimination_entry(
            parent_id=parent_id,
            entry_date=entry_date,
            lines=lines,
            description=f"Eliminate investment in subsidiary",
        )
