"""Practice Scenario models for CPA exam preparation."""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import Enum as PyEnum
from typing import Optional, List, Any

from sqlalchemy import String, Text, Boolean, Integer, ForeignKey, Enum, DateTime, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from src.database import Base


class ScenarioType(str, PyEnum):
    """Types of practice scenarios."""

    JOURNAL_ENTRY = "journal_entry"
    ADJUSTING_ENTRY = "adjusting_entry"
    CONSOLIDATION = "consolidation"
    ANALYSIS = "analysis"


class DifficultyLevel(str, PyEnum):
    """Difficulty levels for scenarios."""

    BASIC = "basic"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


# FAR exam topics for scenario generation
FAR_TOPICS = [
    "revenue_recognition",
    "expense_matching",
    "accruals",
    "deferrals",
    "depreciation",
    "amortization",
    "bad_debt",
    "inventory_costing",
    "inventory_lcm",
    "fixed_asset_acquisition",
    "fixed_asset_disposal",
    "asset_impairment",
    "lease_lessee",
    "lease_lessor",
    "bond_issuance",
    "bond_amortization",
    "bond_retirement",
    "stock_issuance",
    "dividends",
    "treasury_stock",
    "consolidation_acquisition",
    "consolidation_nci",
    "intercompany_elimination",
    "government_fund",
    "nfp_contributions",
]


class PracticeScenario(Base):
    """AI-generated practice scenario for CPA exam preparation."""

    __tablename__ = "practice_scenarios"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    scenario_type: Mapped[ScenarioType] = mapped_column(
        Enum(ScenarioType, name="scenario_type", create_type=False), nullable=False
    )
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    difficulty: Mapped[DifficultyLevel] = mapped_column(
        Enum(DifficultyLevel, name="difficulty_level", create_type=False),
        nullable=False,
        default=DifficultyLevel.INTERMEDIATE,
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    context_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    expected_entries: Mapped[dict] = mapped_column(JSONB, nullable=False)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hints: Mapped[Optional[List[str]]] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    attempts: Mapped[List["ScenarioAttempt"]] = relationship(
        "ScenarioAttempt", back_populates="scenario", cascade="all, delete-orphan"
    )

    @property
    def attempt_count(self) -> int:
        """Number of attempts on this scenario."""
        return len(self.attempts)

    @property
    def average_score(self) -> Optional[float]:
        """Average score across all attempts."""
        scores = [a.score for a in self.attempts if a.score is not None]
        return sum(scores) / len(scores) if scores else None

    def __repr__(self) -> str:
        return f"<PracticeScenario(topic='{self.topic}', difficulty='{self.difficulty.value}')>"


class ScenarioAttempt(Base):
    """User attempt at a practice scenario."""

    __tablename__ = "scenario_attempts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("practice_scenarios.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_entries: Mapped[dict] = mapped_column(JSONB, nullable=False)
    score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    time_taken_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    scenario: Mapped["PracticeScenario"] = relationship(
        "PracticeScenario", back_populates="attempts"
    )

    @property
    def passed(self) -> bool:
        """Check if attempt passed (>= 75%)."""
        return self.score is not None and self.score >= Decimal("75")

    def __repr__(self) -> str:
        return f"<ScenarioAttempt(score={self.score})>"
