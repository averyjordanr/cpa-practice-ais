#!/usr/bin/env python3
"""Seed the database with sample data for CPA practice."""

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import get_db_context
from src.models import Entity, Account, FiscalPeriod
from src.models.entity import EntityType
from src.models.chart_of_accounts import AccountType, NormalBalance
from src.models.period import PeriodType
from src.services import JournalService, PeriodService
from src.models.journal import EntryType


def create_sample_entity(db):
    """Create a sample operating entity."""
    entity = Entity(
        code="ACME",
        name="ACME Corporation",
        entity_type=EntityType.OPERATING,
        fiscal_year_end_month=12,
    )
    db.add(entity)
    db.flush()
    print(f"Created entity: {entity.code} - {entity.name}")
    return entity


def create_chart_of_accounts(db, entity_id):
    """Create a standard chart of accounts."""
    accounts = [
        # Assets (1xxx)
        ("1000", "Assets", AccountType.ASSET, True, None),
        ("1010", "Cash", AccountType.ASSET, False, "Cash and Cash Equivalents"),
        ("1020", "Petty Cash", AccountType.ASSET, False, "Cash and Cash Equivalents"),
        ("1100", "Accounts Receivable", AccountType.ASSET, False, "Accounts Receivable"),
        ("1110", "Allowance for Doubtful Accounts", AccountType.ASSET, False, "Accounts Receivable"),
        ("1200", "Inventory", AccountType.ASSET, False, "Inventory"),
        ("1300", "Prepaid Expenses", AccountType.ASSET, False, "Prepaid Expenses"),
        ("1400", "Property, Plant & Equipment", AccountType.ASSET, True, None),
        ("1410", "Land", AccountType.ASSET, False, "Property, Plant and Equipment"),
        ("1420", "Buildings", AccountType.ASSET, False, "Property, Plant and Equipment"),
        ("1430", "Equipment", AccountType.ASSET, False, "Property, Plant and Equipment"),
        ("1440", "Accumulated Depreciation - Buildings", AccountType.ASSET, False, "Property, Plant and Equipment"),
        ("1450", "Accumulated Depreciation - Equipment", AccountType.ASSET, False, "Property, Plant and Equipment"),
        ("1500", "Intangible Assets", AccountType.ASSET, True, None),
        ("1510", "Goodwill", AccountType.ASSET, False, "Intangible Assets"),
        ("1520", "Patents", AccountType.ASSET, False, "Intangible Assets"),

        # Liabilities (2xxx)
        ("2000", "Liabilities", AccountType.LIABILITY, True, None),
        ("2010", "Accounts Payable", AccountType.LIABILITY, False, "Accounts Payable"),
        ("2020", "Accrued Liabilities", AccountType.LIABILITY, False, "Accrued Liabilities"),
        ("2030", "Unearned Revenue", AccountType.LIABILITY, False, "Deferred Revenue"),
        ("2040", "Wages Payable", AccountType.LIABILITY, False, "Accrued Liabilities"),
        ("2050", "Interest Payable", AccountType.LIABILITY, False, "Accrued Liabilities"),
        ("2100", "Notes Payable - Current", AccountType.LIABILITY, False, "Short-Term Debt"),
        ("2200", "Notes Payable - Long Term", AccountType.LIABILITY, False, "Long-Term Debt"),
        ("2300", "Bonds Payable", AccountType.LIABILITY, False, "Long-Term Debt"),
        ("2310", "Premium on Bonds Payable", AccountType.LIABILITY, False, "Long-Term Debt"),
        ("2320", "Discount on Bonds Payable", AccountType.LIABILITY, False, "Long-Term Debt"),

        # Equity (3xxx)
        ("3000", "Stockholders Equity", AccountType.EQUITY, True, None),
        ("3010", "Common Stock", AccountType.EQUITY, False, "Common Stock"),
        ("3020", "Additional Paid-in Capital", AccountType.EQUITY, False, "Additional Paid-in Capital"),
        ("3030", "Retained Earnings", AccountType.EQUITY, False, "Retained Earnings"),
        ("3040", "Treasury Stock", AccountType.EQUITY, False, "Treasury Stock"),
        ("3050", "Dividends", AccountType.EQUITY, False, "Dividends"),

        # Revenue (4xxx)
        ("4000", "Revenue", AccountType.REVENUE, True, None),
        ("4010", "Sales Revenue", AccountType.REVENUE, False, "Net Sales"),
        ("4020", "Service Revenue", AccountType.REVENUE, False, "Net Sales"),
        ("4030", "Interest Revenue", AccountType.REVENUE, False, "Other Income"),
        ("4040", "Dividend Revenue", AccountType.REVENUE, False, "Other Income"),
        ("4050", "Gain on Sale of Assets", AccountType.REVENUE, False, "Other Income"),

        # Expenses (5xxx-6xxx)
        ("5000", "Cost of Goods Sold", AccountType.EXPENSE, False, "Cost of Goods Sold"),
        ("6000", "Operating Expenses", AccountType.EXPENSE, True, None),
        ("6010", "Salaries and Wages Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6020", "Rent Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6030", "Utilities Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6040", "Depreciation Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6050", "Amortization Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6060", "Bad Debt Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6070", "Insurance Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6080", "Supplies Expense", AccountType.EXPENSE, False, "Operating Expenses"),
        ("6100", "Interest Expense", AccountType.EXPENSE, False, "Interest Expense"),
        ("6200", "Income Tax Expense", AccountType.EXPENSE, False, "Income Tax Expense"),
        ("6300", "Loss on Sale of Assets", AccountType.EXPENSE, False, "Other Expenses"),
    ]

    normal_balance_map = {
        AccountType.ASSET: NormalBalance.DEBIT,
        AccountType.EXPENSE: NormalBalance.DEBIT,
        AccountType.LIABILITY: NormalBalance.CREDIT,
        AccountType.EQUITY: NormalBalance.CREDIT,
        AccountType.REVENUE: NormalBalance.CREDIT,
    }

    created_accounts = {}

    for acct_num, name, acct_type, is_header, fs_line in accounts:
        account = Account(
            entity_id=entity_id,
            account_number=acct_num,
            name=name,
            account_type=acct_type,
            normal_balance=normal_balance_map[acct_type],
            is_header=is_header,
            fs_line_item=fs_line,
        )
        db.add(account)
        db.flush()
        created_accounts[acct_num] = account

    print(f"Created {len(accounts)} accounts")
    return created_accounts


def create_fiscal_periods(db, entity_id):
    """Create fiscal periods for 2024."""
    period_service = PeriodService(db)
    periods = period_service.generate_fiscal_year_periods(
        entity_id=entity_id,
        fiscal_year_start=date(2024, 1, 1),
        period_type=PeriodType.MONTH,
    )
    print(f"Created {len(periods)} fiscal periods for 2024")
    return periods


def create_sample_transactions(db, entity_id, accounts):
    """Create sample journal entries."""
    journal_service = JournalService(db)

    transactions = [
        # Opening balance - Issue stock
        {
            "date": date(2024, 1, 1),
            "description": "Issue common stock for cash",
            "lines": [
                ("1010", Decimal("100000"), Decimal("0")),
                ("3010", Decimal("0"), Decimal("50000")),
                ("3020", Decimal("0"), Decimal("50000")),
            ],
        },
        # Purchase equipment
        {
            "date": date(2024, 1, 5),
            "description": "Purchase equipment for cash",
            "lines": [
                ("1430", Decimal("25000"), Decimal("0")),
                ("1010", Decimal("0"), Decimal("25000")),
            ],
        },
        # Purchase inventory on account
        {
            "date": date(2024, 1, 10),
            "description": "Purchase inventory on account",
            "lines": [
                ("1200", Decimal("15000"), Decimal("0")),
                ("2010", Decimal("0"), Decimal("15000")),
            ],
        },
        # Cash sale
        {
            "date": date(2024, 1, 15),
            "description": "Cash sales for the month",
            "lines": [
                ("1010", Decimal("30000"), Decimal("0")),
                ("4010", Decimal("0"), Decimal("30000")),
            ],
        },
        # Record COGS
        {
            "date": date(2024, 1, 15),
            "description": "Cost of goods sold",
            "lines": [
                ("5000", Decimal("12000"), Decimal("0")),
                ("1200", Decimal("0"), Decimal("12000")),
            ],
        },
        # Credit sale
        {
            "date": date(2024, 1, 20),
            "description": "Sales on account",
            "lines": [
                ("1100", Decimal("8000"), Decimal("0")),
                ("4020", Decimal("0"), Decimal("8000")),
            ],
        },
        # Pay salaries
        {
            "date": date(2024, 1, 25),
            "description": "Pay employee salaries",
            "lines": [
                ("6010", Decimal("5000"), Decimal("0")),
                ("1010", Decimal("0"), Decimal("5000")),
            ],
        },
        # Pay utilities
        {
            "date": date(2024, 1, 30),
            "description": "Pay utilities",
            "lines": [
                ("6030", Decimal("800"), Decimal("0")),
                ("1010", Decimal("0"), Decimal("800")),
            ],
        },
        # Depreciation adjusting entry
        {
            "date": date(2024, 1, 31),
            "description": "Record monthly depreciation",
            "type": EntryType.ADJUSTING,
            "lines": [
                ("6040", Decimal("417"), Decimal("0")),  # 25000 / 5 years / 12 months
                ("1450", Decimal("0"), Decimal("417")),
            ],
        },
        # Bad debt adjusting entry
        {
            "date": date(2024, 1, 31),
            "description": "Estimate uncollectible accounts",
            "type": EntryType.ADJUSTING,
            "lines": [
                ("6060", Decimal("160"), Decimal("0")),  # 2% of 8000 AR
                ("1110", Decimal("0"), Decimal("160")),
            ],
        },
    ]

    for txn in transactions:
        lines = [
            (accounts[acct_num].id, dr, cr, None)
            for acct_num, dr, cr in txn["lines"]
        ]

        entry = journal_service.create_entry(
            entity_id=entity_id,
            entry_date=txn["date"],
            description=txn["description"],
            lines=lines,
            entry_type=txn.get("type", EntryType.STANDARD),
            source="seed",
            auto_post=True,
        )
        print(f"  Posted: {entry.entry_number} - {entry.description}")

    print(f"Created {len(transactions)} journal entries")


def create_subsidiary(db, parent_id):
    """Create a subsidiary entity for consolidation practice."""
    subsidiary = Entity(
        code="ACMESUB",
        name="ACME Subsidiary Inc",
        entity_type=EntityType.OPERATING,
        parent_entity_id=parent_id,
        fiscal_year_end_month=12,
    )
    db.add(subsidiary)
    db.flush()
    print(f"Created subsidiary: {subsidiary.code} - {subsidiary.name}")
    return subsidiary


def main():
    """Main seeding function."""
    print("=" * 50)
    print("CPA Practice AIS - Database Seeder")
    print("=" * 50)

    with get_db_context() as db:
        # Check if data already exists
        from sqlalchemy import select

        existing = db.execute(select(Entity).limit(1)).scalar_one_or_none()
        if existing:
            print("\nDatabase already has data. Skipping seed.")
            print("To reseed, drop and recreate the database.")
            return

        print("\nCreating sample data...")

        # Create main entity
        entity = create_sample_entity(db)

        # Create chart of accounts
        accounts = create_chart_of_accounts(db, entity.id)

        # Create fiscal periods
        create_fiscal_periods(db, entity.id)

        # Create sample transactions
        create_sample_transactions(db, entity.id, accounts)

        # Create subsidiary for consolidation practice
        subsidiary = create_subsidiary(db, entity.id)

        # Create accounts for subsidiary
        sub_accounts = create_chart_of_accounts(db, subsidiary.id)

        # Create periods for subsidiary
        PeriodService(db).generate_fiscal_year_periods(
            entity_id=subsidiary.id,
            fiscal_year_start=date(2024, 1, 1),
            period_type=PeriodType.MONTH,
        )

        db.commit()

        print("\n" + "=" * 50)
        print("Seeding complete!")
        print("=" * 50)
        print(f"\nEntities created: 2 (parent + subsidiary)")
        print(f"Chart of accounts: {len(accounts)} accounts per entity")
        print(f"Fiscal periods: 12 months for 2024")
        print(f"Sample journal entries: 10 transactions")
        print("\nYou can now run the Streamlit app with:")
        print("  streamlit run src/app/main.py")


if __name__ == "__main__":
    main()
