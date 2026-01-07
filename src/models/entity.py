"""Entity (Company) model."""

import uuid
from datetime import datetime
from enum import Enum as PyEnum
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import String, Integer, Boolean, ForeignKey, Enum, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from src.database import Base

if TYPE_CHECKING:
    from src.models.chart_of_accounts import Account
    from src.models.period import FiscalPeriod
    from src.models.journal import JournalEntry


class EntityType(str, PyEnum):
    """Types of entities in the system."""

    OPERATING = "operating"
    HOLDING = "holding"
    ELIMINATION = "elimination"


class Entity(Base):
    """Company or business entity."""

    __tablename__ = "entities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[EntityType] = mapped_column(
        Enum(EntityType, name="entity_type", create_type=False),
        nullable=False,
        default=EntityType.OPERATING,
    )
    parent_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id"), nullable=True
    )
    fiscal_year_end_month: Mapped[int] = mapped_column(
        Integer, nullable=False, default=12
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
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
    parent: Mapped[Optional["Entity"]] = relationship(
        "Entity", remote_side=[id], back_populates="subsidiaries"
    )
    subsidiaries: Mapped[List["Entity"]] = relationship(
        "Entity", back_populates="parent"
    )
    accounts: Mapped[List["Account"]] = relationship(
        "Account", back_populates="entity", cascade="all, delete-orphan"
    )
    fiscal_periods: Mapped[List["FiscalPeriod"]] = relationship(
        "FiscalPeriod", back_populates="entity", cascade="all, delete-orphan"
    )
    journal_entries: Mapped[List["JournalEntry"]] = relationship(
        "JournalEntry", back_populates="entity", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Entity(code='{self.code}', name='{self.name}')>"
