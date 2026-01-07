"""Trial Balance page - View account balances."""

import streamlit as st
import uuid
from datetime import date
from decimal import Decimal
from sqlalchemy import select

from src.database import get_db_context
from src.models import Entity
from src.services import JournalService

st.set_page_config(page_title="Trial Balance", page_icon="📋", layout="wide")

st.title("Trial Balance")


def get_entities():
    """Get list of active entities."""
    with get_db_context() as db:
        return list(
            db.execute(
                select(Entity).where(Entity.is_active == True).order_by(Entity.code)
            ).scalars().all()
        )


# Get entities
try:
    entities = get_entities()
except Exception as e:
    st.error(f"Database error: {e}")
    st.stop()

if not entities:
    st.warning("No entities found.")
    st.stop()

# Controls
col1, col2 = st.columns([2, 1])

with col1:
    entity_options = {f"{e.code} - {e.name}": str(e.id) for e in entities}
    selected_entity_name = st.selectbox("Select Entity", list(entity_options.keys()))
    entity_id = entity_options[selected_entity_name]

with col2:
    as_of_date = st.date_input("As of Date", value=date.today())

# Generate trial balance
try:
    with get_db_context() as db:
        journal_service = JournalService(db)
        trial_balance = journal_service.get_trial_balance(
            uuid.UUID(entity_id), as_of_date
        )

    if trial_balance:
        # Display summary
        total_debits = sum(tb["debit"] for tb in trial_balance)
        total_credits = sum(tb["credit"] for tb in trial_balance)

        st.markdown("---")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Debits", f"${total_debits:,.2f}")
        with col2:
            st.metric("Total Credits", f"${total_credits:,.2f}")
        with col3:
            diff = total_debits - total_credits
            st.metric(
                "Difference",
                f"${abs(diff):,.2f}",
                delta="Balanced" if diff == 0 else "Unbalanced",
                delta_color="normal" if diff == 0 else "inverse",
            )

        st.markdown("---")

        # Group by account type
        st.subheader("Trial Balance Detail")

        # Create display data
        display_data = []
        for tb in trial_balance:
            display_data.append({
                "Account Number": tb["account_number"],
                "Account Name": tb["account_name"],
                "Type": tb["account_type"].title(),
                "Debit": f"${tb['debit']:,.2f}" if tb["debit"] > 0 else "",
                "Credit": f"${tb['credit']:,.2f}" if tb["credit"] > 0 else "",
            })

        # Show by account type
        account_types = ["asset", "liability", "equity", "revenue", "expense"]

        for acct_type in account_types:
            type_data = [d for d in display_data if d["Type"].lower() == acct_type]
            if type_data:
                with st.expander(f"{acct_type.title()}s", expanded=True):
                    st.dataframe(
                        type_data,
                        column_config={
                            "Account Number": st.column_config.TextColumn(width="small"),
                            "Account Name": st.column_config.TextColumn(width="large"),
                            "Type": st.column_config.TextColumn(width="small"),
                            "Debit": st.column_config.TextColumn(width="small"),
                            "Credit": st.column_config.TextColumn(width="small"),
                        },
                        use_container_width=True,
                        hide_index=True,
                    )

        # Totals row
        st.markdown("---")
        st.markdown("### Totals")
        col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
        with col3:
            st.markdown(f"**${total_debits:,.2f}**")
        with col4:
            st.markdown(f"**${total_credits:,.2f}**")

    else:
        st.info("No posted transactions found for this entity and date.")

except Exception as e:
    st.error(f"Error generating trial balance: {e}")

# Export option
st.markdown("---")
if trial_balance:
    import pandas as pd

    df = pd.DataFrame(trial_balance)

    csv = df.to_csv(index=False)
    st.download_button(
        label="Download CSV",
        data=csv,
        file_name=f"trial_balance_{selected_entity_name.split(' - ')[0]}_{as_of_date}.csv",
        mime="text/csv",
    )
