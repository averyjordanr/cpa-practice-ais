"""Dashboard page - Entity overview and key metrics."""

import streamlit as st
from sqlalchemy import select, func

from src.database import get_db_context
from src.models import Entity, Account, JournalEntry, FiscalPeriod, PracticeScenario
from src.models.journal import EntryStatus
from src.models.period import PeriodStatus

st.set_page_config(page_title="Dashboard", page_icon="📊", layout="wide")

st.title("Dashboard")


def get_metrics():
    """Get dashboard metrics from database."""
    with get_db_context() as db:
        entity_count = db.execute(
            select(func.count(Entity.id)).where(Entity.is_active == True)
        ).scalar()

        account_count = db.execute(
            select(func.count(Account.id)).where(Account.is_active == True)
        ).scalar()

        posted_entries = db.execute(
            select(func.count(JournalEntry.id)).where(
                JournalEntry.status == EntryStatus.POSTED
            )
        ).scalar()

        open_periods = db.execute(
            select(func.count(FiscalPeriod.id)).where(
                FiscalPeriod.status == PeriodStatus.OPEN
            )
        ).scalar()

        scenario_count = db.execute(
            select(func.count(PracticeScenario.id)).where(
                PracticeScenario.is_active == True
            )
        ).scalar()

        return {
            "entities": entity_count or 0,
            "accounts": account_count or 0,
            "posted_entries": posted_entries or 0,
            "open_periods": open_periods or 0,
            "scenarios": scenario_count or 0,
        }


def get_entities():
    """Get list of active entities."""
    with get_db_context() as db:
        entities = db.execute(
            select(Entity).where(Entity.is_active == True).order_by(Entity.code)
        ).scalars().all()
        return [
            {
                "id": str(e.id),
                "code": e.code,
                "name": e.name,
                "type": e.entity_type.value,
            }
            for e in entities
        ]


# Display metrics
try:
    metrics = get_metrics()

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric("Entities", metrics["entities"])
    with col2:
        st.metric("Accounts", metrics["accounts"])
    with col3:
        st.metric("Posted Entries", metrics["posted_entries"])
    with col4:
        st.metric("Open Periods", metrics["open_periods"])
    with col5:
        st.metric("Practice Scenarios", metrics["scenarios"])

except Exception as e:
    st.warning(f"Database not connected. Please ensure PostgreSQL is running. Error: {e}")
    st.info("Run `docker-compose up -d postgres` to start the database.")

st.markdown("---")

# Entity list
st.subheader("Entities")

try:
    entities = get_entities()

    if entities:
        st.dataframe(
            entities,
            column_config={
                "id": st.column_config.TextColumn("ID", width="medium"),
                "code": st.column_config.TextColumn("Code", width="small"),
                "name": st.column_config.TextColumn("Name", width="large"),
                "type": st.column_config.TextColumn("Type", width="small"),
            },
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No entities found. Create an entity to get started.")

        with st.expander("Create Entity"):
            with st.form("create_entity"):
                code = st.text_input("Entity Code", placeholder="ACME")
                name = st.text_input("Entity Name", placeholder="ACME Corporation")
                entity_type = st.selectbox(
                    "Entity Type",
                    ["operating", "holding", "elimination"]
                )

                if st.form_submit_button("Create Entity"):
                    if code and name:
                        from src.models.entity import EntityType as ET

                        with get_db_context() as db:
                            entity = Entity(
                                code=code.upper(),
                                name=name,
                                entity_type=ET(entity_type),
                            )
                            db.add(entity)
                            db.commit()
                            st.success(f"Created entity: {code}")
                            st.rerun()
                    else:
                        st.error("Please fill in all fields")

except Exception as e:
    st.error(f"Error loading entities: {e}")

# Quick links
st.markdown("---")
st.subheader("Quick Actions")

col1, col2, col3 = st.columns(3)

with col1:
    if st.button("Create Journal Entry", use_container_width=True):
        st.switch_page("pages/2_journal_entry.py")

with col2:
    if st.button("View Trial Balance", use_container_width=True):
        st.switch_page("pages/3_trial_balance.py")

with col3:
    if st.button("Practice Scenarios", use_container_width=True):
        st.switch_page("pages/5_practice_scenarios.py")
