"""Financial Statements page - Income Statement, Balance Sheet, Cash Flow."""

import streamlit as st
import uuid
from datetime import date
from decimal import Decimal
from sqlalchemy import select, text

from src.database import get_db_context
from src.models import Entity
from src.services import JournalService

st.set_page_config(page_title="Financial Statements", page_icon="📈", layout="wide")

st.title("Financial Statements")


def get_entities():
    """Get list of active entities."""
    with get_db_context() as db:
        return list(
            db.execute(
                select(Entity).where(Entity.is_active == True).order_by(Entity.code)
            ).scalars().all()
        )


def format_currency(amount):
    """Format amount as currency, handling negatives with parentheses."""
    if amount is None:
        return "$0.00"
    if amount < 0:
        return f"(${abs(amount):,.2f})"
    return f"${amount:,.2f}"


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

# Tabs for different statements
tab1, tab2, tab3 = st.tabs(["Income Statement", "Balance Sheet", "Cash Flow"])

try:
    with get_db_context() as db:
        journal_service = JournalService(db)
        trial_balance = journal_service.get_trial_balance(
            uuid.UUID(entity_id), as_of_date
        )

    if not trial_balance:
        st.info("No posted transactions found. Create and post journal entries to generate financial statements.")
        st.stop()

    # Organize by account type
    accounts_by_type = {}
    for tb in trial_balance:
        acct_type = tb["account_type"]
        if acct_type not in accounts_by_type:
            accounts_by_type[acct_type] = []
        accounts_by_type[acct_type].append(tb)

    with tab1:
        st.subheader("Income Statement")
        st.caption(f"For the period ending {as_of_date}")

        st.markdown("---")

        # Revenue section
        st.markdown("### Revenue")
        revenue_total = Decimal("0")
        if "revenue" in accounts_by_type:
            for acct in accounts_by_type["revenue"]:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(f"  {acct['account_name']}")
                with col2:
                    st.write(format_currency(acct["balance"]))
                revenue_total += acct["balance"]

        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("**Total Revenue**")
        with col2:
            st.markdown(f"**{format_currency(revenue_total)}**")

        st.markdown("---")

        # Expenses section
        st.markdown("### Expenses")
        expense_total = Decimal("0")
        if "expense" in accounts_by_type:
            for acct in accounts_by_type["expense"]:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(f"  {acct['account_name']}")
                with col2:
                    st.write(format_currency(acct["balance"]))
                expense_total += acct["balance"]

        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("**Total Expenses**")
        with col2:
            st.markdown(f"**{format_currency(expense_total)}**")

        st.markdown("---")

        # Net Income
        net_income = revenue_total - expense_total
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("## Net Income")
        with col2:
            color = "green" if net_income >= 0 else "red"
            st.markdown(f"## :{color}[{format_currency(net_income)}]")

    with tab2:
        st.subheader("Balance Sheet")
        st.caption(f"As of {as_of_date}")

        st.markdown("---")

        # Assets
        st.markdown("## Assets")
        asset_total = Decimal("0")
        if "asset" in accounts_by_type:
            for acct in accounts_by_type["asset"]:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(f"  {acct['account_name']}")
                with col2:
                    st.write(format_currency(acct["balance"]))
                asset_total += acct["balance"]

        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("**Total Assets**")
        with col2:
            st.markdown(f"**{format_currency(asset_total)}**")

        st.markdown("---")

        # Liabilities
        st.markdown("## Liabilities")
        liability_total = Decimal("0")
        if "liability" in accounts_by_type:
            for acct in accounts_by_type["liability"]:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(f"  {acct['account_name']}")
                with col2:
                    st.write(format_currency(acct["balance"]))
                liability_total += acct["balance"]

        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("**Total Liabilities**")
        with col2:
            st.markdown(f"**{format_currency(liability_total)}**")

        st.markdown("---")

        # Equity
        st.markdown("## Stockholders' Equity")
        equity_total = Decimal("0")
        if "equity" in accounts_by_type:
            for acct in accounts_by_type["equity"]:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(f"  {acct['account_name']}")
                with col2:
                    st.write(format_currency(acct["balance"]))
                equity_total += acct["balance"]

        # Add net income to equity
        col1, col2 = st.columns([3, 1])
        with col1:
            st.write("  Net Income (Current Period)")
        with col2:
            st.write(format_currency(net_income))

        total_equity_with_ni = equity_total + net_income

        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("**Total Stockholders' Equity**")
        with col2:
            st.markdown(f"**{format_currency(total_equity_with_ni)}**")

        st.markdown("---")

        # Total Liabilities and Equity
        total_le = liability_total + total_equity_with_ni
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("## Total Liabilities and Equity")
        with col2:
            st.markdown(f"## {format_currency(total_le)}")

        # Balance check
        if abs(asset_total - total_le) < Decimal("0.01"):
            st.success("Balance Sheet is in balance")
        else:
            st.error(f"Balance Sheet is out of balance by {format_currency(asset_total - total_le)}")

    with tab3:
        st.subheader("Statement of Cash Flows")
        st.caption(f"For the period ending {as_of_date}")

        st.info("""
        The Statement of Cash Flows is generated using dbt transformations.
        Run `docker-compose run dbt dbt run` to generate the cash flow statement.

        The indirect method is used:
        1. Start with Net Income
        2. Add back non-cash expenses (depreciation, amortization)
        3. Adjust for changes in working capital
        4. Show investing and financing activities
        """)

        # Basic version from trial balance
        st.markdown("---")
        st.markdown("### Simplified Cash Position")

        cash_accounts = [
            acct for acct in accounts_by_type.get("asset", [])
            if "cash" in acct["account_name"].lower()
        ]

        if cash_accounts:
            cash_total = sum(acct["balance"] for acct in cash_accounts)
            st.metric("Cash and Cash Equivalents", format_currency(cash_total))
        else:
            st.info("No cash accounts found in trial balance")

except Exception as e:
    st.error(f"Error generating financial statements: {e}")
