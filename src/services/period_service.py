"""Fiscal Period Service - Period management operations."""

import uuid
from datetime import date
from dateutil.relativedelta import relativedelta
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.entity import Entity
from src.models.period import FiscalPeriod, PeriodStatus, PeriodType


class PeriodServiceError(Exception):
    """Base exception for period service errors."""

    pass


class PeriodService:
    """Service for managing fiscal periods."""

    def __init__(self, db: Session):
        self.db = db

    def create_period(
        self,
        entity_id: uuid.UUID,
        period_name: str,
        start_date: date,
        end_date: date,
        period_type: PeriodType = PeriodType.MONTH,
    ) -> FiscalPeriod:
        """
        Create a new fiscal period.

        Args:
            entity_id: The entity this period belongs to
            period_name: Display name for the period
            start_date: Start date of the period
            end_date: End date of the period
            period_type: Type of period (month, quarter, year)

        Returns:
            The created FiscalPeriod
        """
        entity = self.db.get(Entity, entity_id)
        if not entity:
            raise PeriodServiceError(f"Entity {entity_id} not found")

        if end_date < start_date:
            raise PeriodServiceError("End date must be >= start date")

        # Check for overlapping periods
        existing = self.db.execute(
            select(FiscalPeriod).where(
                FiscalPeriod.entity_id == entity_id,
                FiscalPeriod.start_date <= end_date,
                FiscalPeriod.end_date >= start_date,
            )
        ).scalar_one_or_none()

        if existing:
            raise PeriodServiceError(
                f"Period overlaps with existing period: {existing.period_name}"
            )

        period = FiscalPeriod(
            entity_id=entity_id,
            period_name=period_name,
            start_date=start_date,
            end_date=end_date,
            period_type=period_type,
            status=PeriodStatus.OPEN,
        )

        self.db.add(period)
        self.db.flush()
        return period

    def generate_fiscal_year_periods(
        self,
        entity_id: uuid.UUID,
        fiscal_year_start: date,
        period_type: PeriodType = PeriodType.MONTH,
    ) -> List[FiscalPeriod]:
        """
        Generate all periods for a fiscal year.

        Args:
            entity_id: The entity to create periods for
            fiscal_year_start: First day of the fiscal year
            period_type: Type of periods to create

        Returns:
            List of created FiscalPeriod objects
        """
        entity = self.db.get(Entity, entity_id)
        if not entity:
            raise PeriodServiceError(f"Entity {entity_id} not found")

        periods = []
        current_start = fiscal_year_start

        if period_type == PeriodType.MONTH:
            num_periods = 12
            increment = relativedelta(months=1)
        elif period_type == PeriodType.QUARTER:
            num_periods = 4
            increment = relativedelta(months=3)
        else:  # YEAR
            num_periods = 1
            increment = relativedelta(years=1)

        for i in range(num_periods):
            next_start = current_start + increment
            end_date = next_start - relativedelta(days=1)

            # Generate period name
            if period_type == PeriodType.MONTH:
                period_name = current_start.strftime("%B %Y")
            elif period_type == PeriodType.QUARTER:
                quarter = (current_start.month - 1) // 3 + 1
                period_name = f"Q{quarter} {current_start.year}"
            else:
                period_name = f"FY {current_start.year}"

            period = self.create_period(
                entity_id=entity_id,
                period_name=period_name,
                start_date=current_start,
                end_date=end_date,
                period_type=period_type,
            )
            periods.append(period)
            current_start = next_start

        return periods

    def close_period(self, period_id: uuid.UUID) -> FiscalPeriod:
        """
        Close a fiscal period.

        Args:
            period_id: ID of the period to close

        Returns:
            The closed FiscalPeriod
        """
        period = self.db.get(FiscalPeriod, period_id)
        if not period:
            raise PeriodServiceError(f"Period {period_id} not found")

        if period.status == PeriodStatus.LOCKED:
            raise PeriodServiceError("Cannot close a locked period")

        period.status = PeriodStatus.CLOSED
        self.db.flush()
        return period

    def lock_period(self, period_id: uuid.UUID) -> FiscalPeriod:
        """
        Lock a fiscal period permanently.

        Args:
            period_id: ID of the period to lock

        Returns:
            The locked FiscalPeriod
        """
        period = self.db.get(FiscalPeriod, period_id)
        if not period:
            raise PeriodServiceError(f"Period {period_id} not found")

        period.status = PeriodStatus.LOCKED
        self.db.flush()
        return period

    def reopen_period(self, period_id: uuid.UUID) -> FiscalPeriod:
        """
        Reopen a closed fiscal period.

        Args:
            period_id: ID of the period to reopen

        Returns:
            The reopened FiscalPeriod
        """
        period = self.db.get(FiscalPeriod, period_id)
        if not period:
            raise PeriodServiceError(f"Period {period_id} not found")

        if period.status == PeriodStatus.LOCKED:
            raise PeriodServiceError("Cannot reopen a locked period")

        period.status = PeriodStatus.OPEN
        self.db.flush()
        return period

    def get_current_period(self, entity_id: uuid.UUID) -> Optional[FiscalPeriod]:
        """
        Get the current open period for an entity.

        Args:
            entity_id: The entity to get the current period for

        Returns:
            The current FiscalPeriod or None
        """
        today = date.today()
        return self.db.execute(
            select(FiscalPeriod).where(
                FiscalPeriod.entity_id == entity_id,
                FiscalPeriod.start_date <= today,
                FiscalPeriod.end_date >= today,
                FiscalPeriod.status == PeriodStatus.OPEN,
            )
        ).scalar_one_or_none()

    def get_open_periods(self, entity_id: uuid.UUID) -> List[FiscalPeriod]:
        """
        Get all open periods for an entity.

        Args:
            entity_id: The entity to get open periods for

        Returns:
            List of open FiscalPeriod objects
        """
        return list(
            self.db.execute(
                select(FiscalPeriod)
                .where(
                    FiscalPeriod.entity_id == entity_id,
                    FiscalPeriod.status == PeriodStatus.OPEN,
                )
                .order_by(FiscalPeriod.start_date)
            ).scalars().all()
        )
