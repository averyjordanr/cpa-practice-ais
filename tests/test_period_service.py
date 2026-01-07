"""Tests for Period Service."""

import pytest
from datetime import date

from src.services.period_service import PeriodService, PeriodServiceError
from src.models.period import PeriodStatus, PeriodType


class TestPeriodService:
    """Test cases for PeriodService."""

    def test_create_period(self, db_session, sample_entity):
        """Test creating a fiscal period."""
        service = PeriodService(db_session)

        period = service.create_period(
            entity_id=sample_entity.id,
            period_name="Q1 2024",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 3, 31),
            period_type=PeriodType.QUARTER,
        )

        assert period is not None
        assert period.period_name == "Q1 2024"
        assert period.status == PeriodStatus.OPEN
        assert period.period_type == PeriodType.QUARTER

    def test_overlapping_period_raises_error(self, db_session, sample_entity):
        """Test that overlapping periods raise an error."""
        service = PeriodService(db_session)

        # Create first period
        service.create_period(
            entity_id=sample_entity.id,
            period_name="January 2024",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )

        # Try to create overlapping period
        with pytest.raises(PeriodServiceError) as exc_info:
            service.create_period(
                entity_id=sample_entity.id,
                period_name="Early Jan 2024",
                start_date=date(2024, 1, 15),
                end_date=date(2024, 2, 15),
            )

        assert "overlaps" in str(exc_info.value).lower()

    def test_generate_fiscal_year_periods(self, db_session, sample_entity):
        """Test generating all periods for a fiscal year."""
        service = PeriodService(db_session)

        periods = service.generate_fiscal_year_periods(
            entity_id=sample_entity.id,
            fiscal_year_start=date(2024, 1, 1),
            period_type=PeriodType.MONTH,
        )

        assert len(periods) == 12

        # Check first and last periods
        assert periods[0].period_name == "January 2024"
        assert periods[0].start_date == date(2024, 1, 1)
        assert periods[0].end_date == date(2024, 1, 31)

        assert periods[11].period_name == "December 2024"
        assert periods[11].start_date == date(2024, 12, 1)
        assert periods[11].end_date == date(2024, 12, 31)

    def test_generate_quarterly_periods(self, db_session, sample_entity):
        """Test generating quarterly periods."""
        service = PeriodService(db_session)

        periods = service.generate_fiscal_year_periods(
            entity_id=sample_entity.id,
            fiscal_year_start=date(2024, 1, 1),
            period_type=PeriodType.QUARTER,
        )

        assert len(periods) == 4

        assert periods[0].period_name == "Q1 2024"
        assert periods[1].period_name == "Q2 2024"
        assert periods[2].period_name == "Q3 2024"
        assert periods[3].period_name == "Q4 2024"

    def test_close_period(self, db_session, sample_entity, sample_period):
        """Test closing a fiscal period."""
        service = PeriodService(db_session)

        closed = service.close_period(sample_period.id)

        assert closed.status == PeriodStatus.CLOSED

    def test_lock_period(self, db_session, sample_entity, sample_period):
        """Test locking a fiscal period."""
        service = PeriodService(db_session)

        locked = service.lock_period(sample_period.id)

        assert locked.status == PeriodStatus.LOCKED

    def test_reopen_closed_period(self, db_session, sample_entity, sample_period):
        """Test reopening a closed period."""
        service = PeriodService(db_session)

        # Close then reopen
        service.close_period(sample_period.id)
        reopened = service.reopen_period(sample_period.id)

        assert reopened.status == PeriodStatus.OPEN

    def test_cannot_reopen_locked_period(self, db_session, sample_entity, sample_period):
        """Test that locked periods cannot be reopened."""
        service = PeriodService(db_session)

        service.lock_period(sample_period.id)

        with pytest.raises(PeriodServiceError) as exc_info:
            service.reopen_period(sample_period.id)

        assert "locked" in str(exc_info.value).lower()

    def test_get_current_period(self, db_session, sample_entity):
        """Test getting the current open period."""
        service = PeriodService(db_session)

        # Create a period for today
        today = date.today()
        start = today.replace(day=1)
        if today.month == 12:
            end = date(today.year + 1, 1, 1)
        else:
            end = today.replace(month=today.month + 1, day=1)
        end = date(end.year, end.month, 1) - timedelta(days=1)

        from datetime import timedelta

        period = service.create_period(
            entity_id=sample_entity.id,
            period_name="Current Month",
            start_date=start,
            end_date=end,
        )

        current = service.get_current_period(sample_entity.id)

        assert current is not None
        assert current.id == period.id

    def test_get_open_periods(self, db_session, sample_entity):
        """Test getting all open periods."""
        service = PeriodService(db_session)

        # Create multiple periods
        p1 = service.create_period(
            entity_id=sample_entity.id,
            period_name="Period 1",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )

        p2 = service.create_period(
            entity_id=sample_entity.id,
            period_name="Period 2",
            start_date=date(2024, 2, 1),
            end_date=date(2024, 2, 29),
        )

        p3 = service.create_period(
            entity_id=sample_entity.id,
            period_name="Period 3",
            start_date=date(2024, 3, 1),
            end_date=date(2024, 3, 31),
        )

        # Close one period
        service.close_period(p2.id)

        open_periods = service.get_open_periods(sample_entity.id)

        assert len(open_periods) == 2
        assert all(p.status == PeriodStatus.OPEN for p in open_periods)
