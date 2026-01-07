"""Scenario Generator - OpenAI-powered CPA exam practice scenarios."""

import json
import uuid
from decimal import Decimal
from typing import Optional, List, Dict, Any

from openai import OpenAI
from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.scenario import (
    PracticeScenario,
    ScenarioAttempt,
    ScenarioType,
    DifficultyLevel,
    FAR_TOPICS,
)


class ScenarioGeneratorError(Exception):
    """Base exception for scenario generator errors."""

    pass


# System prompt for generating accounting scenarios
SYSTEM_PROMPT = """You are an expert CPA exam instructor creating practice problems for the FAR (Financial Accounting and Reporting) section. Generate realistic accounting scenarios that test understanding of GAAP.

Your responses must be valid JSON matching this schema:
{
    "prompt": "The problem statement presented to the student",
    "context_data": {
        "company_name": "Example Corp",
        "fiscal_year": "2024",
        "additional_info": {}
    },
    "expected_entries": [
        {
            "account": "Account Name",
            "debit": 1000.00,
            "credit": 0.00,
            "memo": "Optional explanation"
        }
    ],
    "explanation": "Detailed explanation of the correct answer and accounting treatment",
    "hints": ["Hint 1", "Hint 2", "Hint 3"]
}

Guidelines:
1. Use realistic company names and amounts
2. Include all relevant details needed to solve the problem
3. Ensure journal entries are balanced (debits = credits)
4. Provide clear, educational explanations
5. Include 2-3 progressive hints
6. Follow current GAAP/FASB standards
"""

# Topic-specific prompts
TOPIC_PROMPTS = {
    "depreciation": "Create a depreciation problem involving {method} method for a fixed asset. Include original cost, salvage value, useful life, and ask for the journal entry to record depreciation.",
    "revenue_recognition": "Create a revenue recognition problem involving {scenario}. Include contract details and ask for the appropriate journal entries under ASC 606.",
    "bad_debt": "Create a bad debt problem using the {method} method. Include relevant AR balances and historical data.",
    "inventory_costing": "Create an inventory costing problem using {method}. Include purchase and sales transactions.",
    "lease_lessee": "Create a {lease_type} lease problem from the lessee perspective. Include lease terms, payments, and discount rate.",
    "bond_issuance": "Create a bond {scenario} problem. Include face value, stated rate, market rate, and term.",
    "consolidation_acquisition": "Create a business combination problem using the acquisition method. Include purchase price, fair values, and ask for goodwill calculation.",
    "stock_issuance": "Create a stock issuance problem involving {type}. Include number of shares, par value, and issue price.",
}


class ScenarioGenerator:
    """Service for generating AI-powered practice scenarios."""

    def __init__(self, db: Session):
        self.db = db
        settings = get_settings()
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def generate_scenario(
        self,
        topic: str,
        difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE,
        scenario_type: ScenarioType = ScenarioType.JOURNAL_ENTRY,
        custom_parameters: Optional[Dict[str, Any]] = None,
    ) -> PracticeScenario:
        """
        Generate a new practice scenario using OpenAI.

        Args:
            topic: The FAR topic to generate a scenario for
            difficulty: Difficulty level of the scenario
            scenario_type: Type of scenario (journal entry, analysis, etc.)
            custom_parameters: Optional parameters to customize the scenario

        Returns:
            The created PracticeScenario
        """
        if topic not in FAR_TOPICS:
            raise ScenarioGeneratorError(
                f"Invalid topic: {topic}. Valid topics: {FAR_TOPICS}"
            )

        # Build the user prompt
        user_prompt = self._build_prompt(topic, difficulty, scenario_type, custom_parameters)

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.7,
            )

            content = response.choices[0].message.content
            scenario_data = json.loads(content)

            # Validate the response
            self._validate_scenario_data(scenario_data)

            # Create the scenario
            scenario = PracticeScenario(
                scenario_type=scenario_type,
                topic=topic,
                difficulty=difficulty,
                prompt=scenario_data["prompt"],
                context_data=scenario_data.get("context_data"),
                expected_entries=scenario_data["expected_entries"],
                explanation=scenario_data.get("explanation"),
                hints=scenario_data.get("hints"),
            )

            self.db.add(scenario)
            self.db.flush()
            return scenario

        except json.JSONDecodeError as e:
            raise ScenarioGeneratorError(f"Failed to parse AI response: {e}")
        except Exception as e:
            raise ScenarioGeneratorError(f"Failed to generate scenario: {e}")

    def _build_prompt(
        self,
        topic: str,
        difficulty: DifficultyLevel,
        scenario_type: ScenarioType,
        custom_parameters: Optional[Dict[str, Any]],
    ) -> str:
        """Build the user prompt for scenario generation."""
        difficulty_desc = {
            DifficultyLevel.BASIC: "straightforward with clear numbers and simple calculations",
            DifficultyLevel.INTERMEDIATE: "moderately complex with some judgment required",
            DifficultyLevel.ADVANCED: "complex with multiple steps and professional judgment",
        }

        base_prompt = f"""Generate a {difficulty.value} level {scenario_type.value} problem about {topic.replace('_', ' ')}.

Difficulty characteristics: {difficulty_desc[difficulty]}

"""
        # Add topic-specific guidance if available
        topic_base = topic.split("_")[0]
        if topic_base in TOPIC_PROMPTS:
            params = custom_parameters or {}
            try:
                base_prompt += TOPIC_PROMPTS[topic_base].format(**params)
            except KeyError:
                pass  # Use default prompt if parameters don't match

        return base_prompt

    def _validate_scenario_data(self, data: Dict[str, Any]) -> None:
        """Validate the generated scenario data."""
        required_fields = ["prompt", "expected_entries"]
        for field in required_fields:
            if field not in data:
                raise ScenarioGeneratorError(f"Missing required field: {field}")

        # Validate entries are balanced
        if data["expected_entries"]:
            total_debits = sum(
                Decimal(str(e.get("debit", 0))) for e in data["expected_entries"]
            )
            total_credits = sum(
                Decimal(str(e.get("credit", 0))) for e in data["expected_entries"]
            )
            if total_debits != total_credits:
                raise ScenarioGeneratorError(
                    f"Generated entries are unbalanced: DR {total_debits} != CR {total_credits}"
                )

    def grade_attempt(
        self,
        scenario_id: uuid.UUID,
        user_entries: List[Dict[str, Any]],
        time_taken_seconds: Optional[int] = None,
    ) -> ScenarioAttempt:
        """
        Grade a user's attempt at a scenario.

        Args:
            scenario_id: ID of the scenario being attempted
            user_entries: List of user's journal entry answers
            time_taken_seconds: Time taken to complete

        Returns:
            The graded ScenarioAttempt
        """
        scenario = self.db.get(PracticeScenario, scenario_id)
        if not scenario:
            raise ScenarioGeneratorError(f"Scenario {scenario_id} not found")

        # Grade the attempt
        score, feedback = self._grade_entries(
            scenario.expected_entries, user_entries
        )

        attempt = ScenarioAttempt(
            scenario_id=scenario_id,
            user_entries=user_entries,
            score=Decimal(str(score)),
            feedback=feedback,
            time_taken_seconds=time_taken_seconds,
        )

        self.db.add(attempt)
        self.db.flush()
        return attempt

    def _grade_entries(
        self,
        expected: List[Dict[str, Any]],
        submitted: List[Dict[str, Any]],
    ) -> tuple[float, str]:
        """
        Grade submitted entries against expected entries.

        Returns:
            Tuple of (score percentage, feedback string)
        """
        if not submitted:
            return 0.0, "No entries submitted."

        # Check if entries are balanced
        user_debits = sum(Decimal(str(e.get("debit", 0))) for e in submitted)
        user_credits = sum(Decimal(str(e.get("credit", 0))) for e in submitted)

        if user_debits != user_credits:
            return 0.0, f"Entries are not balanced. Debits: {user_debits}, Credits: {user_credits}"

        # Calculate score based on matching accounts and amounts
        total_points = len(expected)
        earned_points = 0
        feedback_items = []

        expected_normalized = self._normalize_entries(expected)
        submitted_normalized = self._normalize_entries(submitted)

        for exp_entry in expected_normalized:
            matched = False
            for sub_entry in submitted_normalized:
                if self._entries_match(exp_entry, sub_entry):
                    earned_points += 1
                    matched = True
                    break

            if not matched:
                feedback_items.append(
                    f"Missing: {exp_entry['account']} - "
                    f"DR {exp_entry['debit']} / CR {exp_entry['credit']}"
                )

        # Check for extra entries
        for sub_entry in submitted_normalized:
            matched = any(
                self._entries_match(sub_entry, exp) for exp in expected_normalized
            )
            if not matched:
                feedback_items.append(
                    f"Unexpected: {sub_entry['account']} - "
                    f"DR {sub_entry['debit']} / CR {sub_entry['credit']}"
                )

        score = (earned_points / total_points) * 100 if total_points > 0 else 0

        if score >= 100:
            feedback = "Perfect! All entries are correct."
        elif score >= 75:
            feedback = "Good work! Minor issues:\n" + "\n".join(feedback_items)
        elif score >= 50:
            feedback = "Partial credit. Issues found:\n" + "\n".join(feedback_items)
        else:
            feedback = "Review needed. Issues:\n" + "\n".join(feedback_items)

        return score, feedback

    def _normalize_entries(self, entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize entries for comparison."""
        return [
            {
                "account": str(e.get("account", "")).lower().strip(),
                "debit": Decimal(str(e.get("debit", 0))),
                "credit": Decimal(str(e.get("credit", 0))),
            }
            for e in entries
        ]

    def _entries_match(
        self, entry1: Dict[str, Any], entry2: Dict[str, Any], tolerance: Decimal = Decimal("0.01")
    ) -> bool:
        """Check if two entries match (with tolerance for rounding)."""
        if entry1["account"] != entry2["account"]:
            return False

        debit_diff = abs(entry1["debit"] - entry2["debit"])
        credit_diff = abs(entry1["credit"] - entry2["credit"])

        return debit_diff <= tolerance and credit_diff <= tolerance

    def get_random_scenario(
        self,
        topic: Optional[str] = None,
        difficulty: Optional[DifficultyLevel] = None,
    ) -> Optional[PracticeScenario]:
        """
        Get a random existing scenario, optionally filtered.

        Args:
            topic: Filter by topic
            difficulty: Filter by difficulty

        Returns:
            A random PracticeScenario or None
        """
        from sqlalchemy import func, select

        query = select(PracticeScenario).where(PracticeScenario.is_active == True)

        if topic:
            query = query.where(PracticeScenario.topic == topic)
        if difficulty:
            query = query.where(PracticeScenario.difficulty == difficulty)

        query = query.order_by(func.random()).limit(1)

        return self.db.execute(query).scalar_one_or_none()
