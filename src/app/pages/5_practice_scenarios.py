"""Practice Scenarios page - AI-generated CPA exam practice."""

import streamlit as st
import uuid
import json
from decimal import Decimal
from datetime import datetime

from src.database import get_db_context
from src.models.scenario import (
    PracticeScenario,
    ScenarioAttempt,
    ScenarioType,
    DifficultyLevel,
    FAR_TOPICS,
)
from src.services import ScenarioGenerator
from src.config import get_settings

st.set_page_config(page_title="Practice Scenarios", page_icon="📚", layout="wide")

st.title("CPA Exam Practice Scenarios")

# Check for OpenAI API key
settings = get_settings()
if not settings.openai_api_key:
    st.warning("OpenAI API key not configured. Set OPENAI_API_KEY in your .env file to generate new scenarios.")

# Initialize session state
if "current_scenario" not in st.session_state:
    st.session_state.current_scenario = None
if "user_entries" not in st.session_state:
    st.session_state.user_entries = []
if "start_time" not in st.session_state:
    st.session_state.start_time = None
if "show_answer" not in st.session_state:
    st.session_state.show_answer = False

# Tabs
tab1, tab2, tab3 = st.tabs(["Practice", "Generate New", "History"])

with tab1:
    st.subheader("Current Scenario")

    if st.session_state.current_scenario:
        scenario = st.session_state.current_scenario

        # Scenario info
        col1, col2, col3 = st.columns(3)
        with col1:
            st.info(f"**Topic:** {scenario['topic'].replace('_', ' ').title()}")
        with col2:
            st.info(f"**Difficulty:** {scenario['difficulty']}")
        with col3:
            st.info(f"**Type:** {scenario['scenario_type'].replace('_', ' ').title()}")

        st.markdown("---")

        # Problem prompt
        st.markdown("### Problem")
        st.markdown(scenario["prompt"])

        # Context data if available
        if scenario.get("context_data"):
            with st.expander("Additional Information"):
                st.json(scenario["context_data"])

        st.markdown("---")

        # Hint system
        if scenario.get("hints") and not st.session_state.show_answer:
            st.markdown("### Hints")
            hints = scenario["hints"]
            for i, hint in enumerate(hints):
                if st.button(f"Show Hint {i + 1}", key=f"hint_{i}"):
                    st.info(hint)

        st.markdown("---")

        # Answer input
        st.markdown("### Your Answer")
        st.markdown("Enter your journal entry:")

        # Entry lines
        if not st.session_state.user_entries:
            st.session_state.user_entries = [
                {"account": "", "debit": 0.0, "credit": 0.0}
            ]

        entries_to_remove = []

        for i, entry in enumerate(st.session_state.user_entries):
            col1, col2, col3, col4 = st.columns([3, 1, 1, 0.5])

            with col1:
                account = st.text_input(
                    "Account" if i == 0 else "",
                    value=entry["account"],
                    key=f"ans_acct_{i}",
                    placeholder="Account name",
                )
                st.session_state.user_entries[i]["account"] = account

            with col2:
                debit = st.number_input(
                    "Debit" if i == 0 else "",
                    value=float(entry["debit"]),
                    min_value=0.0,
                    step=0.01,
                    key=f"ans_dr_{i}",
                )
                st.session_state.user_entries[i]["debit"] = debit

            with col3:
                credit = st.number_input(
                    "Credit" if i == 0 else "",
                    value=float(entry["credit"]),
                    min_value=0.0,
                    step=0.01,
                    key=f"ans_cr_{i}",
                )
                st.session_state.user_entries[i]["credit"] = credit

            with col4:
                if i > 0:
                    if st.button("X", key=f"rm_ans_{i}"):
                        entries_to_remove.append(i)

        for idx in sorted(entries_to_remove, reverse=True):
            st.session_state.user_entries.pop(idx)
            st.rerun()

        if st.button("+ Add Line"):
            st.session_state.user_entries.append({"account": "", "debit": 0.0, "credit": 0.0})
            st.rerun()

        # Totals
        total_dr = sum(e["debit"] for e in st.session_state.user_entries)
        total_cr = sum(e["credit"] for e in st.session_state.user_entries)

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total Debits", f"${total_dr:,.2f}")
        with col2:
            st.metric("Total Credits", f"${total_cr:,.2f}")

        if total_dr != total_cr:
            st.warning("Entry is not balanced!")

        st.markdown("---")

        # Submit and check
        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("Check Answer", type="primary"):
                st.session_state.show_answer = True

        with col2:
            if st.button("Show Solution"):
                st.session_state.show_answer = True

        with col3:
            if st.button("New Scenario"):
                st.session_state.current_scenario = None
                st.session_state.user_entries = []
                st.session_state.show_answer = False
                st.rerun()

        # Show answer/feedback
        if st.session_state.show_answer:
            st.markdown("---")
            st.markdown("### Correct Answer")

            expected = scenario["expected_entries"]
            for entry in expected:
                dr = f"${entry.get('debit', 0):,.2f}" if entry.get("debit", 0) > 0 else ""
                cr = f"${entry.get('credit', 0):,.2f}" if entry.get("credit", 0) > 0 else ""
                st.write(f"  {entry['account']}: DR {dr} CR {cr}")

            if scenario.get("explanation"):
                st.markdown("### Explanation")
                st.markdown(scenario["explanation"])

    else:
        st.info("No scenario loaded. Generate a new scenario or select from history.")

        # Quick start buttons
        st.markdown("### Quick Start")
        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("Basic Depreciation"):
                st.session_state.current_scenario = {
                    "id": str(uuid.uuid4()),
                    "topic": "depreciation",
                    "difficulty": "basic",
                    "scenario_type": "journal_entry",
                    "prompt": """
                    ABC Company purchased equipment on January 1, 2024 for $50,000.
                    The equipment has an estimated useful life of 5 years and a salvage value of $5,000.
                    Using the straight-line method, prepare the journal entry to record
                    depreciation expense for the year ended December 31, 2024.
                    """,
                    "expected_entries": [
                        {"account": "Depreciation Expense", "debit": 9000, "credit": 0},
                        {"account": "Accumulated Depreciation - Equipment", "debit": 0, "credit": 9000},
                    ],
                    "explanation": """
                    Straight-line depreciation = (Cost - Salvage Value) / Useful Life
                    = ($50,000 - $5,000) / 5 years = $9,000 per year

                    The entry debits Depreciation Expense (increasing expenses) and
                    credits Accumulated Depreciation (a contra-asset account).
                    """,
                    "hints": [
                        "Calculate annual depreciation using the straight-line formula",
                        "Depreciation Expense is debited, Accumulated Depreciation is credited",
                    ],
                }
                st.session_state.start_time = datetime.now()
                st.rerun()

        with col2:
            if st.button("Revenue Recognition"):
                st.session_state.current_scenario = {
                    "id": str(uuid.uuid4()),
                    "topic": "revenue_recognition",
                    "difficulty": "intermediate",
                    "scenario_type": "journal_entry",
                    "prompt": """
                    XYZ Services provided consulting services to a client on December 15, 2024.
                    The total contract price is $15,000. As of December 31, 2024, XYZ has
                    completed all performance obligations but has not yet received payment.

                    Prepare the journal entry to recognize revenue on December 15, 2024.
                    """,
                    "expected_entries": [
                        {"account": "Accounts Receivable", "debit": 15000, "credit": 0},
                        {"account": "Service Revenue", "debit": 0, "credit": 15000},
                    ],
                    "explanation": """
                    Under ASC 606, revenue is recognized when performance obligations are satisfied.
                    Since XYZ completed all performance obligations, revenue should be recognized
                    even though payment hasn't been received.

                    Debit Accounts Receivable (asset) and Credit Service Revenue.
                    """,
                    "hints": [
                        "Revenue is recognized when performance obligations are satisfied",
                        "Since services are complete but not paid, use Accounts Receivable",
                    ],
                }
                st.session_state.start_time = datetime.now()
                st.rerun()

        with col3:
            if st.button("Bad Debt Expense"):
                st.session_state.current_scenario = {
                    "id": str(uuid.uuid4()),
                    "topic": "bad_debt",
                    "difficulty": "intermediate",
                    "scenario_type": "adjusting_entry",
                    "prompt": """
                    At December 31, 2024, Delta Corp has Accounts Receivable of $200,000.
                    Using the aging of receivables method, management estimates that $8,000
                    of receivables will be uncollectible.

                    The Allowance for Doubtful Accounts has a current credit balance of $2,000.

                    Prepare the adjusting entry for bad debt expense.
                    """,
                    "expected_entries": [
                        {"account": "Bad Debt Expense", "debit": 6000, "credit": 0},
                        {"account": "Allowance for Doubtful Accounts", "debit": 0, "credit": 6000},
                    ],
                    "explanation": """
                    Using the allowance method, we need to adjust the Allowance for Doubtful Accounts
                    to the required ending balance of $8,000.

                    Current balance: $2,000 (credit)
                    Required balance: $8,000 (credit)
                    Adjustment needed: $6,000

                    Debit Bad Debt Expense and Credit Allowance for Doubtful Accounts.
                    """,
                    "hints": [
                        "The Allowance account needs to end at $8,000",
                        "Calculate: Required balance - Current balance = Adjustment needed",
                    ],
                }
                st.session_state.start_time = datetime.now()
                st.rerun()

with tab2:
    st.subheader("Generate New Scenario")

    if not settings.openai_api_key:
        st.error("OpenAI API key required to generate scenarios.")
    else:
        col1, col2 = st.columns(2)

        with col1:
            topic = st.selectbox(
                "Topic",
                FAR_TOPICS,
                format_func=lambda x: x.replace("_", " ").title()
            )

        with col2:
            difficulty = st.selectbox(
                "Difficulty",
                [d.value for d in DifficultyLevel],
                format_func=lambda x: x.title()
            )

        scenario_type = st.selectbox(
            "Scenario Type",
            [t.value for t in ScenarioType],
            format_func=lambda x: x.replace("_", " ").title()
        )

        if st.button("Generate Scenario", type="primary"):
            with st.spinner("Generating scenario with AI..."):
                try:
                    with get_db_context() as db:
                        generator = ScenarioGenerator(db)
                        scenario = generator.generate_scenario(
                            topic=topic,
                            difficulty=DifficultyLevel(difficulty),
                            scenario_type=ScenarioType(scenario_type),
                        )
                        db.commit()

                        st.session_state.current_scenario = {
                            "id": str(scenario.id),
                            "topic": scenario.topic,
                            "difficulty": scenario.difficulty.value,
                            "scenario_type": scenario.scenario_type.value,
                            "prompt": scenario.prompt,
                            "context_data": scenario.context_data,
                            "expected_entries": scenario.expected_entries,
                            "explanation": scenario.explanation,
                            "hints": scenario.hints,
                        }
                        st.session_state.user_entries = []
                        st.session_state.show_answer = False
                        st.session_state.start_time = datetime.now()

                        st.success("Scenario generated! Go to Practice tab.")

                except Exception as e:
                    st.error(f"Error generating scenario: {e}")

with tab3:
    st.subheader("Practice History")

    try:
        with get_db_context() as db:
            from sqlalchemy import select, func

            # Get scenario statistics
            stats = db.execute(
                select(
                    PracticeScenario.topic,
                    func.count(ScenarioAttempt.id).label("attempts"),
                    func.avg(ScenarioAttempt.score).label("avg_score"),
                )
                .join(ScenarioAttempt, PracticeScenario.id == ScenarioAttempt.scenario_id, isouter=True)
                .group_by(PracticeScenario.topic)
            ).all()

            if stats:
                st.markdown("### Performance by Topic")

                for topic, attempts, avg_score in stats:
                    col1, col2, col3 = st.columns([2, 1, 1])
                    with col1:
                        st.write(topic.replace("_", " ").title())
                    with col2:
                        st.write(f"{attempts or 0} attempts")
                    with col3:
                        if avg_score:
                            color = "green" if avg_score >= 75 else "orange" if avg_score >= 50 else "red"
                            st.markdown(f":{color}[{avg_score:.1f}%]")
                        else:
                            st.write("--")
            else:
                st.info("No practice history yet. Start practicing to see your progress!")

    except Exception as e:
        st.error(f"Error loading history: {e}")
