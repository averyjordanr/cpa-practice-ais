"""CPA Practice AIS - Main Streamlit Application."""

import streamlit as st

# Page configuration
st.set_page_config(
    page_title="CPA Practice AIS",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E3A5F;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #666;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
    }
    .stButton>button {
        width: 100%;
    }
</style>
""", unsafe_allow_html=True)


def main():
    """Main application entry point."""
    # Header
    st.markdown('<p class="main-header">CPA Practice AIS</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-header">Accounting Information System for CPA Exam Practice (FAR)</p>',
        unsafe_allow_html=True
    )

    # Sidebar navigation info
    st.sidebar.title("Navigation")
    st.sidebar.markdown("""
    Use the pages in the sidebar to:

    - **Dashboard**: View entity overview and key metrics
    - **Journal Entry**: Create and post journal entries
    - **Trial Balance**: View account balances
    - **Financial Statements**: Generate income statement, balance sheet
    - **Practice Scenarios**: AI-generated exam practice
    - **Consolidations**: Multi-entity consolidation
    """)

    # Main content - Welcome page
    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Getting Started")
        st.markdown("""
        This Accounting Information System helps you practice for the CPA FAR exam with:

        1. **Double-Entry Enforcement**: All journal entries must balance
        2. **Period Controls**: Proper fiscal period management
        3. **Multi-Entity Support**: Parent/subsidiary consolidations
        4. **AI-Generated Scenarios**: Practice problems on FAR topics
        5. **Financial Statements**: Auto-generated via dbt
        """)

        st.markdown("### Quick Actions")
        if st.button("Create Journal Entry", type="primary"):
            st.switch_page("pages/2_journal_entry.py")

        if st.button("Practice Scenarios"):
            st.switch_page("pages/5_practice_scenarios.py")

    with col2:
        st.markdown("### FAR Topics Covered")

        topics = [
            ("Revenue Recognition", "ASC 606 five-step model"),
            ("Depreciation", "Straight-line, double-declining, units"),
            ("Leases", "Operating and finance lease accounting"),
            ("Inventory", "FIFO, LIFO, weighted average, LCM"),
            ("Bonds", "Issuance, amortization, retirement"),
            ("Consolidations", "Acquisition method, eliminations"),
            ("Equity", "Stock issuance, dividends, treasury stock"),
            ("Government/NFP", "Fund accounting basics"),
        ]

        for topic, description in topics:
            with st.expander(topic):
                st.write(description)

    # Footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #888; font-size: 0.9rem;">
        CPA Practice AIS | Built with PostgreSQL, Python, Streamlit, and dbt
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
