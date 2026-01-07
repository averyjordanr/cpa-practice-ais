"""Pytest fixtures for testing."""

import pytest
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database import Base
from src.models import Entity, Account, FiscalPeriod
from src.models.entity import EntityType
from src.models.chart_of_accounts import AccountType, NormalBalance
from src.models.period import PeriodStatus, PeriodType


@pytest.fixture(scope="session")
def engine():
    """Create test database engine."""
    # Use in-memory SQLite for testing
    engine = create_engine(
        "sqlite:///:memory:",
        echo=False,
    )
    return engine


@pytest.fixture(scope="session")
def tables(engine):
    """Create all tables."""
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db_session(engine, tables):
    """Create a new database session for each test."""
    Session = sessionmaker(bind=engine)
    session = Session()

    yield session

    session.rollback()
    session.close()


@pytest.fixture
def sample_entity(db_session):
    """Create a sample entity for testing."""
    entity = Entity(
        id=uuid.uuid4(),
        code="TEST",
        name="Test Corporation",
        entity_type=EntityType.OPERATING,
        fiscal_year_end_month=12,
    )
    db_session.add(entity)
    db_session.flush()
    return entity


@pytest.fixture
def sample_accounts(db_session, sample_entity):
    """Create sample chart of accounts."""
    accounts = [
        Account(
            entity_id=sample_entity.id,
            account_number="1000",
            name="Cash",
            account_type=AccountType.ASSET,
            normal_balance=NormalBalance.DEBIT,
            is_header=False,
        ),
        Account(
            entity_id=sample_entity.id,
            account_number="1100",
            name="Accounts Receivable",
            account_type=AccountType.ASSET,
            normal_balance=NormalBalance.DEBIT,
            is_header=False,
        ),
        Account(
            entity_id=sample_entity.id,
            account_number="2000",
            name="Accounts Payable",
            account_type=AccountType.LIABILITY,
            normal_balance=NormalBalance.CREDIT,
            is_header=False,
        ),
        Account(
            entity_id=sample_entity.id,
            account_number="3000",
            name="Common Stock",
            account_type=AccountType.EQUITY,
            normal_balance=NormalBalance.CREDIT,
            is_header=False,
        ),
        Account(
            entity_id=sample_entity.id,
            account_number="4000",
            name="Service Revenue",
            account_type=AccountType.REVENUE,
            normal_balance=NormalBalance.CREDIT,
            is_header=False,
        ),
        Account(
            entity_id=sample_entity.id,
            account_number="5000",
            name="Salary Expense",
            account_type=AccountType.EXPENSE,
            normal_balance=NormalBalance.DEBIT,
            is_header=False,
        ),
    ]

    for account in accounts:
        db_session.add(account)

    db_session.flush()
    return {acct.account_number: acct for acct in accounts}


@pytest.fixture
def sample_period(db_session, sample_entity):
    """Create a sample fiscal period."""
    period = FiscalPeriod(
        entity_id=sample_entity.id,
        period_name="January 2024",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
        status=PeriodStatus.OPEN,
        period_type=PeriodType.MONTH,
    )
    db_session.add(period)
    db_session.flush()
    return period


@pytest.fixture
def sample_subsidiary(db_session, sample_entity):
    """Create a subsidiary entity for consolidation testing."""
    subsidiary = Entity(
        id=uuid.uuid4(),
        code="TESTSUB",
        name="Test Subsidiary Inc",
        entity_type=EntityType.OPERATING,
        parent_entity_id=sample_entity.id,
        fiscal_year_end_month=12,
    )
    db_session.add(subsidiary)
    db_session.flush()
    return subsidiary
