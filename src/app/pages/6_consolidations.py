"""Consolidations page - Multi-entity consolidation operations."""

import streamlit as st
import uuid
from datetime import date
from decimal import Decimal
from sqlalchemy import select

from src.database import get_db_context
from src.models import Entity
from src.models.entity import EntityType
from src.services import ConsolidationService, JournalService

st.set_page_config(page_title="Consolidations", page_icon="🏢", layout="wide")

st.title("Multi-Entity Consolidations")


def get_parent_entities():
    """Get entities that have subsidiaries."""
    with get_db_context() as db:
        # Get entities that are either holding companies or have subsidiaries
        parents = db.execute(
            select(Entity).where(
                Entity.is_active == True,
                Entity.entity_type.in_([EntityType.HOLDING, EntityType.OPERATING])
            ).order_by(Entity.code)
        ).scalars().all()

        # Filter to those with subsidiaries
        result = []
        for entity in parents:
            subs = db.execute(
                select(Entity).where(
                    Entity.parent_entity_id == entity.id,
                    Entity.is_active == True
                )
            ).scalars().all()
            if subs or entity.entity_type == EntityType.HOLDING:
                result.append({
                    "entity": entity,
                    "subsidiaries": subs
                })

        return result


def format_currency(amount):
    """Format amount as currency."""
    if amount is None:
        return "$0.00"
    if amount < 0:
        return f"(${abs(amount):,.2f})"
    return f"${amount:,.2f}"


# Introduction
st.markdown("""
Consolidation accounting combines the financial statements of a parent company
and its subsidiaries into one set of consolidated financial statements.

**Key concepts for CPA FAR:**
- Acquisition method of accounting
- Elimination of intercompany transactions
- Non-controlling interest (NCI)
- Goodwill calculation
""")

st.markdown("---")

# Tabs
tab1, tab2, tab3 = st.tabs(["Consolidated Trial Balance", "Intercompany Analysis", "Elimination Entries"])

with tab1:
    st.subheader("Consolidated Trial Balance")

    try:
        parent_entities = get_parent_entities()

        if not parent_entities:
            st.info("""
            No consolidation groups found. To use consolidation features:
            1. Create a parent entity (holding or operating company)
            2. Create subsidiary entities with parent_entity_id set to the parent
            3. Post transactions to both entities
            """)
        else:
            # Select parent entity
            parent_options = {
                f"{p['entity'].code} - {p['entity'].name}": str(p['entity'].id)
                for p in parent_entities
            }
            selected_parent = st.selectbox(
                "Select Consolidation Group",
                list(parent_options.keys())
            )
            parent_id = parent_options[selected_parent]

            # Show group structure
            selected_group = next(
                p for p in parent_entities if str(p['entity'].id) == parent_id
            )

            col1, col2 = st.columns([2, 1])

            with col1:
                st.markdown("### Group Structure")
                st.write(f"**Parent:** {selected_group['entity'].code} - {selected_group['entity'].name}")
                if selected_group['subsidiaries']:
                    st.write("**Subsidiaries:**")
                    for sub in selected_group['subsidiaries']:
                        st.write(f"  - {sub.code} - {sub.name}")
                else:
                    st.write("*No subsidiaries*")

            with col2:
                as_of_date = st.date_input("As of Date", value=date.today())

            st.markdown("---")

            if st.button("Generate Consolidated Trial Balance"):
                with st.spinner("Generating consolidated trial balance..."):
                    try:
                        with get_db_context() as db:
                            consolidation_service = ConsolidationService(db)
                            consolidated_tb = consolidation_service.generate_consolidated_trial_balance(
                                uuid.UUID(parent_id), as_of_date
                            )

                            if consolidated_tb:
                                st.markdown("### Consolidated Trial Balance")

                                # Display as table
                                display_data = []
                                for item in consolidated_tb:
                                    display_data.append({
                                        "Account": item["account_number"],
                                        "Name": item["account_name"],
                                        "Type": item["account_type"],
                                        "Combined": format_currency(item.get("combined_balance", 0)),
                                        "Eliminations": format_currency(item.get("elimination_balance", 0)),
                                        "Consolidated": format_currency(item.get("consolidated_balance", 0)),
                                    })

                                st.dataframe(display_data, use_container_width=True, hide_index=True)

                                # Totals
                                total_consolidated = sum(
                                    item.get("consolidated_balance", Decimal("0"))
                                    for item in consolidated_tb
                                )
                                st.metric("Total Consolidated", format_currency(total_consolidated))
                            else:
                                st.info("No data available for consolidation.")

                    except Exception as e:
                        st.error(f"Error generating consolidated trial balance: {e}")

    except Exception as e:
        st.error(f"Database error: {e}")

with tab2:
    st.subheader("Intercompany Transaction Analysis")

    st.markdown("""
    Intercompany transactions between entities in a consolidation group must be
    eliminated to avoid double-counting revenue, expenses, assets, and liabilities.

    **Common intercompany transactions:**
    - Intercompany sales/purchases
    - Intercompany loans (receivables/payables)
    - Management fees
    - Dividends
    """)

    try:
        parent_entities = get_parent_entities()

        if parent_entities:
            parent_options = {
                f"{p['entity'].code} - {p['entity'].name}": str(p['entity'].id)
                for p in parent_entities
            }
            selected_parent = st.selectbox(
                "Select Group",
                list(parent_options.keys()),
                key="ic_parent"
            )
            parent_id = parent_options[selected_parent]

            ic_date = st.date_input("As of Date", value=date.today(), key="ic_date")

            if st.button("Analyze Intercompany Transactions"):
                with st.spinner("Analyzing..."):
                    try:
                        with get_db_context() as db:
                            consolidation_service = ConsolidationService(db)
                            intercompany = consolidation_service.identify_intercompany_transactions(
                                uuid.UUID(parent_id), ic_date
                            )

                            if intercompany:
                                st.markdown("### Intercompany Balances")

                                for item in intercompany:
                                    col1, col2 = st.columns([3, 1])
                                    with col1:
                                        st.write(
                                            f"**{item['account_number']}** - {item['account_name']} "
                                            f"({item['entity_code']})"
                                        )
                                    with col2:
                                        st.write(format_currency(item['balance']))

                                st.markdown("---")
                                st.info(
                                    "These balances should be eliminated in consolidation. "
                                    "Create elimination entries in the 'Elimination Entries' tab."
                                )
                            else:
                                st.success("No intercompany transactions identified.")

                    except Exception as e:
                        st.error(f"Error analyzing intercompany transactions: {e}")

    except Exception as e:
        st.error(f"Error: {e}")

with tab3:
    st.subheader("Elimination Entries")

    st.markdown("""
    Elimination entries are recorded in a separate elimination entity to remove
    the effects of intercompany transactions during consolidation.

    **Types of elimination entries:**
    1. Investment in subsidiary vs. subsidiary equity
    2. Intercompany receivables/payables
    3. Intercompany sales/purchases
    4. Intercompany profit in inventory
    """)

    try:
        parent_entities = get_parent_entities()

        if parent_entities:
            parent_options = {
                f"{p['entity'].code} - {p['entity'].name}": str(p['entity'].id)
                for p in parent_entities
            }
            selected_parent = st.selectbox(
                "Select Group",
                list(parent_options.keys()),
                key="elim_parent"
            )
            parent_id = parent_options[selected_parent]

            st.markdown("---")

            # Get or create elimination entity
            with get_db_context() as db:
                consolidation_service = ConsolidationService(db)

                try:
                    elim_entity = consolidation_service.get_or_create_elimination_entity(
                        uuid.UUID(parent_id)
                    )
                    db.commit()

                    st.success(f"Elimination entity: **{elim_entity.code}**")

                    # Show existing elimination entries
                    st.markdown("### Existing Elimination Entries")

                    journal_service = JournalService(db)
                    from src.models.journal import EntryType

                    elim_entries = db.execute(
                        select(JournalEntry).where(
                            JournalEntry.entity_id == elim_entity.id,
                            JournalEntry.entry_type == EntryType.ELIMINATING
                        ).order_by(JournalEntry.entry_date.desc())
                    ).scalars().all()

                    if elim_entries:
                        for entry in elim_entries:
                            with st.expander(f"{entry.entry_number} - {entry.entry_date}"):
                                st.write(f"**Description:** {entry.description}")
                                st.write(f"**Status:** {entry.status.value}")

                                for line in entry.lines:
                                    dr = f"${line.debit:,.2f}" if line.debit > 0 else ""
                                    cr = f"${line.credit:,.2f}" if line.credit > 0 else ""
                                    st.write(f"  {line.account.account_number}: DR {dr} CR {cr}")
                    else:
                        st.info("No elimination entries recorded yet.")

                except Exception as e:
                    st.error(f"Error with elimination entity: {e}")

    except Exception as e:
        st.error(f"Error: {e}")

# Educational content
st.markdown("---")
st.markdown("### FAR Exam Tips: Consolidations")

with st.expander("Acquisition Method Basics"):
    st.markdown("""
    1. **Identify the acquirer** - The entity that obtains control
    2. **Determine acquisition date** - When control is obtained
    3. **Measure consideration transferred** - Fair value of assets given
    4. **Recognize identifiable assets and liabilities** - At fair value
    5. **Recognize goodwill or bargain purchase gain**

    **Goodwill** = Consideration transferred - Fair value of net identifiable assets
    """)

with st.expander("Non-controlling Interest (NCI)"):
    st.markdown("""
    NCI represents the equity in a subsidiary not attributable to the parent.

    **Measurement options:**
    - Fair value (full goodwill method)
    - Proportionate share of subsidiary's net assets (partial goodwill)

    NCI is presented in the equity section of the consolidated balance sheet.
    """)

with st.expander("Common Elimination Entries"):
    st.markdown("""
    **Investment elimination:**
    ```
    DR Common Stock - Subsidiary
    DR Retained Earnings - Subsidiary
    DR Goodwill (if applicable)
        CR Investment in Subsidiary
        CR NCI (if less than 100% owned)
    ```

    **Intercompany receivables/payables:**
    ```
    DR Intercompany Payable
        CR Intercompany Receivable
    ```

    **Intercompany sales:**
    ```
    DR Sales
        CR Cost of Goods Sold
    ```
    """)
