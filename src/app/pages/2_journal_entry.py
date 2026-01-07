"""Journal Entry page - Create and manage journal entries."""

import streamlit as st
from datetime import date
from decimal import Decimal
from sqlalchemy import select

from src.database import get_db_context
from src.models import Entity, Account, FiscalPeriod, JournalEntry
from src.models.journal import EntryType, EntryStatus
from src.models.period import PeriodStatus
from src.services import JournalService

st.set_page_config(page_title="Journal Entry", page_icon="📝", layout="wide")

st.title("Journal Entry")

# Initialize session state for entry lines
if "je_lines" not in st.session_state:
    st.session_state.je_lines = [
        {"account_id": None, "debit": Decimal("0"), "credit": Decimal("0"), "memo": ""}
    ]


def get_entities():
    """Get list of active entities."""
    with get_db_context() as db:
        return list(
            db.execute(
                select(Entity).where(Entity.is_active == True).order_by(Entity.code)
            ).scalars().all()
        )


def get_accounts(entity_id):
    """Get accounts for an entity."""
    with get_db_context() as db:
        return list(
            db.execute(
                select(Account).where(
                    Account.entity_id == entity_id,
                    Account.is_active == True,
                    Account.is_header == False,
                ).order_by(Account.account_number)
            ).scalars().all()
        )


def get_open_periods(entity_id):
    """Get open periods for an entity."""
    with get_db_context() as db:
        return list(
            db.execute(
                select(FiscalPeriod).where(
                    FiscalPeriod.entity_id == entity_id,
                    FiscalPeriod.status == PeriodStatus.OPEN,
                ).order_by(FiscalPeriod.start_date)
            ).scalars().all()
        )


def get_recent_entries(entity_id, limit=10):
    """Get recent journal entries for an entity."""
    with get_db_context() as db:
        return list(
            db.execute(
                select(JournalEntry)
                .where(JournalEntry.entity_id == entity_id)
                .order_by(JournalEntry.created_at.desc())
                .limit(limit)
            ).scalars().all()
        )


# Get entities
try:
    entities = get_entities()
except Exception as e:
    st.error(f"Database error: {e}")
    st.info("Please ensure the database is running and initialized.")
    st.stop()

if not entities:
    st.warning("No entities found. Please create an entity first.")
    if st.button("Go to Dashboard"):
        st.switch_page("pages/1_dashboard.py")
    st.stop()

# Entity selector
entity_options = {f"{e.code} - {e.name}": str(e.id) for e in entities}
selected_entity_name = st.selectbox("Select Entity", list(entity_options.keys()))
entity_id = entity_options[selected_entity_name]

# Tabs for create/view
tab1, tab2 = st.tabs(["Create Entry", "View Entries"])

with tab1:
    st.subheader("Create Journal Entry")

    # Entry header
    col1, col2, col3 = st.columns(3)

    with col1:
        entry_date = st.date_input("Entry Date", value=date.today())

    with col2:
        entry_type = st.selectbox(
            "Entry Type",
            [e.value for e in EntryType],
            format_func=lambda x: x.replace("_", " ").title()
        )

    with col3:
        description = st.text_input("Description", placeholder="Enter description")

    st.markdown("---")
    st.markdown("### Entry Lines")

    # Get accounts for selected entity
    import uuid
    accounts = get_accounts(uuid.UUID(entity_id))

    if not accounts:
        st.warning("No accounts found for this entity. Please set up the chart of accounts first.")
    else:
        account_options = {
            f"{a.account_number} - {a.name}": str(a.id) for a in accounts
        }

        # Display entry lines
        total_debits = Decimal("0")
        total_credits = Decimal("0")

        lines_to_remove = []

        for i, line in enumerate(st.session_state.je_lines):
            col1, col2, col3, col4, col5 = st.columns([3, 2, 2, 2, 1])

            with col1:
                acct_key = st.selectbox(
                    "Account",
                    list(account_options.keys()),
                    key=f"acct_{i}",
                    label_visibility="collapsed" if i > 0 else "visible",
                )
                st.session_state.je_lines[i]["account_id"] = account_options[acct_key]

            with col2:
                debit = st.number_input(
                    "Debit",
                    min_value=0.0,
                    step=0.01,
                    key=f"debit_{i}",
                    label_visibility="collapsed" if i > 0 else "visible",
                )
                st.session_state.je_lines[i]["debit"] = Decimal(str(debit))
                total_debits += Decimal(str(debit))

            with col3:
                credit = st.number_input(
                    "Credit",
                    min_value=0.0,
                    step=0.01,
                    key=f"credit_{i}",
                    label_visibility="collapsed" if i > 0 else "visible",
                )
                st.session_state.je_lines[i]["credit"] = Decimal(str(credit))
                total_credits += Decimal(str(credit))

            with col4:
                memo = st.text_input(
                    "Memo",
                    key=f"memo_{i}",
                    label_visibility="collapsed" if i > 0 else "visible",
                )
                st.session_state.je_lines[i]["memo"] = memo

            with col5:
                if i > 0:  # Don't allow removing the first line
                    if st.button("X", key=f"remove_{i}"):
                        lines_to_remove.append(i)

        # Remove marked lines
        for idx in sorted(lines_to_remove, reverse=True):
            st.session_state.je_lines.pop(idx)
            st.rerun()

        # Add line button
        if st.button("+ Add Line"):
            st.session_state.je_lines.append(
                {"account_id": None, "debit": Decimal("0"), "credit": Decimal("0"), "memo": ""}
            )
            st.rerun()

        # Totals
        st.markdown("---")
        col1, col2, col3 = st.columns([3, 2, 2])

        with col2:
            st.metric("Total Debits", f"${total_debits:,.2f}")

        with col3:
            st.metric("Total Credits", f"${total_credits:,.2f}")

        # Balance check
        is_balanced = total_debits == total_credits and total_debits > 0
        if is_balanced:
            st.success("Entry is balanced")
        elif total_debits > 0 or total_credits > 0:
            diff = abs(total_debits - total_credits)
            st.error(f"Entry is NOT balanced. Difference: ${diff:,.2f}")

        # Submit buttons
        st.markdown("---")
        col1, col2, col3 = st.columns(3)

        with col1:
            save_draft = st.button("Save as Draft", disabled=not is_balanced)

        with col2:
            post_entry = st.button("Post Entry", type="primary", disabled=not is_balanced)

        if save_draft or post_entry:
            if not description:
                st.error("Please enter a description")
            else:
                try:
                    with get_db_context() as db:
                        journal_service = JournalService(db)

                        # Prepare lines
                        lines = [
                            (
                                uuid.UUID(line["account_id"]),
                                line["debit"],
                                line["credit"],
                                line["memo"] if line["memo"] else None,
                            )
                            for line in st.session_state.je_lines
                            if line["debit"] > 0 or line["credit"] > 0
                        ]

                        entry = journal_service.create_entry(
                            entity_id=uuid.UUID(entity_id),
                            entry_date=entry_date,
                            description=description,
                            lines=lines,
                            entry_type=EntryType(entry_type),
                            source="manual",
                            auto_post=post_entry,
                        )

                        db.commit()

                        action = "posted" if post_entry else "saved as draft"
                        st.success(f"Entry {entry.entry_number} {action} successfully!")

                        # Reset form
                        st.session_state.je_lines = [
                            {"account_id": None, "debit": Decimal("0"), "credit": Decimal("0"), "memo": ""}
                        ]
                        st.rerun()

                except Exception as e:
                    st.error(f"Error creating entry: {e}")

with tab2:
    st.subheader("Recent Journal Entries")

    try:
        entries = get_recent_entries(uuid.UUID(entity_id))

        if entries:
            for entry in entries:
                with st.expander(
                    f"{entry.entry_number} | {entry.entry_date} | {entry.status.value.upper()}"
                ):
                    st.write(f"**Description:** {entry.description}")
                    st.write(f"**Type:** {entry.entry_type.value}")
                    st.write(f"**Source:** {entry.source}")

                    if entry.lines:
                        st.markdown("**Lines:**")
                        for line in entry.lines:
                            acct = line.account
                            dr = f"${line.debit:,.2f}" if line.debit > 0 else ""
                            cr = f"${line.credit:,.2f}" if line.credit > 0 else ""
                            st.text(f"  {acct.account_number} {acct.name}: DR {dr} CR {cr}")
        else:
            st.info("No journal entries found for this entity.")

    except Exception as e:
        st.error(f"Error loading entries: {e}")
