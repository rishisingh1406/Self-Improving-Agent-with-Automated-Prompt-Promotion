from app.db.database import SessionLocal

from app.db.repositories import PromptRegistry

from app.evaluation.models import EvaluationCase
from app.evaluation.runner import EvaluationRunner

from app.improvement.candidate_generator import CandidateGenerator
from app.improvement.loop import ImprovementLoop
from app.improvement.tournament import TournamentRunner

from app.promotion.models import PromotionPolicy


# ============================================================
# FAKE LLM
# ============================================================


class FakeCandidateLLM:
    """
    Deterministic candidate generator for Day 90.

    Every call generates the next prompt version:

        Cycle 1 -> V2
        Cycle 2 -> V3
        Cycle 3 -> V4
    """

    counter = 0

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        FakeCandidateLLM.counter += 1

        version = FakeCandidateLLM.counter + 1

        return f"""
{{
    "prompt_text": "IMPROVED PROMPT V{version}",
    "rationale": "The candidate fixes the current regression.",
    "targeted_failures": ["case_02"],
    "expected_improvements": [
        "Improve correctness",
        "Address failing regression case"
    ]
}}
"""


# ============================================================
# DETERMINISTIC ANSWER GENERATOR
# ============================================================


def answer_generator(
    prompt: str,
    question: str,
) -> str:
    """
    Deterministic evaluation environment.

    We intentionally create a progressive improvement path:

        ORIGINAL PROMPT      -> 27/30
        IMPROVED PROMPT V2   -> 28/30
        IMPROVED PROMPT V3   -> 29/30
        IMPROVED PROMPT V4   -> 30/30

    This allows Day 90 to verify three complete
    improvement cycles instead of stopping after V2.
    """

    # --------------------------------------------------------
    # V1 — Original production prompt
    #
    # Fails:
    #   case_02
    #   case_03
    #   case_04
    #
    # Score = 27 / 30
    # --------------------------------------------------------

    if prompt == "ORIGINAL PROMPT":

        if question in {
            "Question 2",
            "Question 3",
            "Question 4",
        }:
            return "Wrong answer."

        return "The expected answer is correct."

    # --------------------------------------------------------
    # V2
    #
    # Fixes case_02.
    #
    # Still fails:
    #   case_03
    #   case_04
    #
    # Score = 28 / 30
    # --------------------------------------------------------

    if prompt == "IMPROVED PROMPT V2":

        if question in {
            "Question 3",
            "Question 4",
        }:
            return "Wrong answer."

        return "The expected answer is correct."

    # --------------------------------------------------------
    # V3
    #
    # Fixes case_03.
    #
    # Still fails:
    #   case_04
    #
    # Score = 29 / 30
    # --------------------------------------------------------

    if prompt == "IMPROVED PROMPT V3":

        if question == "Question 4":
            return "Wrong answer."

        return "The expected answer is correct."

    # --------------------------------------------------------
    # V4
    #
    # Fixes the final regression.
    #
    # Score = 30 / 30
    # --------------------------------------------------------

    if prompt == "IMPROVED PROMPT V4":
        return "The expected answer is correct."

    # --------------------------------------------------------
    # Safety fallback
    # --------------------------------------------------------

    return "Wrong answer."


# ============================================================
# BUILD EVALUATION SUITE
# ============================================================


def build_cases() -> list[EvaluationCase]:
    """
    Build the complete Day 90 regression suite.

    Production tournament requires exactly 30 cases.
    """

    cases = []

    for i in range(1, 31):
        cases.append(
            EvaluationCase(
                case_id=f"case_{i:02d}",
                question=f"Question {i}",
                expected_answer=(
                    "The expected answer is correct."
                ),
            )
        )

    return cases


# ============================================================
# TEST
# ============================================================


def test_three_improvement_cycles_and_rollback():

    db = SessionLocal()

    try:

        registry = PromptRegistry(db)

        # ====================================================
        # 0. RESET TEST STATE
        # ====================================================

        FakeCandidateLLM.counter = 0

        existing_agent = registry.get_agent(
            "day90-three-cycle-test-agent"
        )

        if existing_agent is not None:
            db.delete(existing_agent)
            db.commit()

        # ====================================================
        # 1. CREATE TEST AGENT
        # ====================================================

        agent = registry.create_agent(
            name="day90-three-cycle-test-agent",
            description=(
                "Day 90 integration test for three "
                "self-improvement cycles and rollback."
            ),
        )

        # ====================================================
        # 2. CREATE BASELINE PRODUCTION PROMPT
        # ====================================================

        baseline_prompt = registry.create_prompt_version(
            agent_id=agent.id,
            prompt_text="ORIGINAL PROMPT",
            change_reason="Initial production prompt.",
            parent_version=None,

            # Stored production metadata.
            #
            # The actual evaluation is performed by
            # EvaluationRunner.
            overall_score=1.0,
            faithfulness_score=1.0,
            relevancy_score=1.0,
            correctness_score=1.0,
        )

        # Bootstrap approval.
        baseline_prompt.approval_status = "approved"
        baseline_prompt.approved_by = "test-bootstrap"

        db.commit()

        # Put V1 into production.
        registry.promote_prompt(
            agent_id=agent.id,
            version=baseline_prompt.version,
            reason="Bootstrap production prompt.",
            approved_by="test-bootstrap",
        )

        active = registry.get_active_prompt(agent.id)

        assert active is not None
        assert active.version == 1
        assert active.active is True

        # ====================================================
        # 3. BUILD EVALUATION SUITE
        # ====================================================

        cases = build_cases()

        assert len(cases) == 30

        # ====================================================
        # 4. BUILD EVALUATION PIPELINE
        # ====================================================

        evaluator = EvaluationRunner(
            answer_generator=answer_generator,
        )

        candidate_generator = CandidateGenerator(
            llm_client=FakeCandidateLLM(),
        )

        tournament_runner = TournamentRunner(
            evaluation_runner=evaluator,
        )

        # ====================================================
        # 5. BUILD IMPROVEMENT LOOP
        # ====================================================

        improvement_loop = ImprovementLoop(
            registry=registry,
            evaluation_runner=evaluator,
            candidate_generator=candidate_generator,
            tournament_runner=tournament_runner,

            # Each improvement must gain at least:

            # 28/30 - 27/30 = 0.0333
            # 29/30 - 28/30 = 0.0333
            # 30/30 - 29/30 = 0.0333

            # Therefore 0.03 allows every improvement.
            promotion_policy=PromotionPolicy(
                min_improvement_margin=0.03,
            ),

            # One cycle per run.
            #
            # Human approval happens between runs.
            max_cycles=1,
        )

        # ====================================================
        # CYCLE 1
        # ====================================================

        result_1 = improvement_loop.run(
            agent_id=agent.id,
            cases=cases,
        )

        assert result_1.completed is True
        assert len(result_1.cycles) == 1

        cycle_1 = result_1.cycles[0]

        # ----------------------------------------------------
        # Baseline V1
        # ----------------------------------------------------

        assert cycle_1.baseline_version == 1

        assert (
            cycle_1.baseline_evaluation.failed_cases
            == 3
        )

        assert (
            cycle_1.baseline_evaluation.overall_score
            == 27 / 30
        )

        # ----------------------------------------------------
        # Candidate V2
        # ----------------------------------------------------

        assert cycle_1.candidate is not None

        assert (
            cycle_1.candidate.prompt_text
            == "IMPROVED PROMPT V2"
        )

        assert (
            cycle_1.candidate_evaluation
            is not None
        )

        assert (
            cycle_1.candidate_evaluation.overall_score
            == 28 / 30
        )

        assert (
            cycle_1.candidate_evaluation.overall_score
            > cycle_1.baseline_evaluation.overall_score
        )

        # ----------------------------------------------------
        # Promotion decision
        # ----------------------------------------------------

        assert (
            cycle_1.promotion_decision
            is not None
        )

        assert (
            cycle_1.promotion_decision.promote
            is True
        )

        assert cycle_1.approval_requested is True

        # ----------------------------------------------------
        # V2 must be pending, NOT active
        # ----------------------------------------------------

        candidate_v2 = registry.get_prompt(
            agent.id,
            cycle_1.candidate_version,
        )

        assert candidate_v2 is not None

        assert (
            candidate_v2.approval_status
            == "pending"
        )

        assert candidate_v2.active is False

        # ----------------------------------------------------
        # Human approves V2
        # ----------------------------------------------------

        promoted_v2 = registry.approve_prompt(
            agent_id=agent.id,
            candidate_version=candidate_v2.version,
            approved_by="human-reviewer",
            reason="Cycle 1 approved.",
        )

        assert promoted_v2.version == 2
        assert promoted_v2.active is True
        assert promoted_v2.approval_status == "approved"

        active = registry.get_active_prompt(agent.id)

        assert active is not None
        assert active.version == 2

        # ====================================================
        # CYCLE 2
        # ====================================================

        result_2 = improvement_loop.run(
            agent_id=agent.id,
            cases=cases,
        )

        assert result_2.completed is True
        assert len(result_2.cycles) == 1

        cycle_2 = result_2.cycles[0]

        # ----------------------------------------------------
        # Baseline V2
        # ----------------------------------------------------

        assert cycle_2.baseline_version == 2

        assert (
            cycle_2.baseline_evaluation.failed_cases
            == 2
        )

        assert (
            cycle_2.baseline_evaluation.overall_score
            == 28 / 30
        )

        # ----------------------------------------------------
        # Candidate V3
        # ----------------------------------------------------

        assert cycle_2.candidate is not None

        assert (
            cycle_2.candidate.prompt_text
            == "IMPROVED PROMPT V3"
        )

        assert (
            cycle_2.candidate_evaluation
            is not None
        )

        assert (
            cycle_2.candidate_evaluation.overall_score
            == 29 / 30
        )

        assert (
            cycle_2.candidate_evaluation.overall_score
            > cycle_2.baseline_evaluation.overall_score
        )

        # ----------------------------------------------------
        # Promotion decision
        # ----------------------------------------------------

        assert (
            cycle_2.promotion_decision
            is not None
        )

        assert (
            cycle_2.promotion_decision.promote
            is True
        )

        assert cycle_2.approval_requested is True

        # ----------------------------------------------------
        # V3 pending
        # ----------------------------------------------------

        candidate_v3 = registry.get_prompt(
            agent.id,
            cycle_2.candidate_version,
        )

        assert candidate_v3 is not None
        assert candidate_v3.approval_status == "pending"
        assert candidate_v3.active is False

        # ----------------------------------------------------
        # Human approves V3
        # ----------------------------------------------------

        promoted_v3 = registry.approve_prompt(
            agent_id=agent.id,
            candidate_version=candidate_v3.version,
            approved_by="human-reviewer",
            reason="Cycle 2 approved.",
        )

        assert promoted_v3.version == 3
        assert promoted_v3.active is True
        assert promoted_v3.approval_status == "approved"

        active = registry.get_active_prompt(agent.id)

        assert active is not None
        assert active.version == 3

        # ====================================================
        # CYCLE 3
        # ====================================================

        result_3 = improvement_loop.run(
            agent_id=agent.id,
            cases=cases,
        )

        assert result_3.completed is True
        assert len(result_3.cycles) == 1

        cycle_3 = result_3.cycles[0]

        # ----------------------------------------------------
        # Baseline V3
        # ----------------------------------------------------

        assert cycle_3.baseline_version == 3

        assert (
            cycle_3.baseline_evaluation.failed_cases
            == 1
        )

        assert (
            cycle_3.baseline_evaluation.overall_score
            == 29 / 30
        )

        # ----------------------------------------------------
        # Candidate V4
        # ----------------------------------------------------

        assert cycle_3.candidate is not None

        assert (
            cycle_3.candidate.prompt_text
            == "IMPROVED PROMPT V4"
        )

        assert (
            cycle_3.candidate_evaluation
            is not None
        )

        assert (
            cycle_3.candidate_evaluation.overall_score
            == 30 / 30
        )

        assert (
            cycle_3.candidate_evaluation.overall_score
            > cycle_3.baseline_evaluation.overall_score
        )

        # ----------------------------------------------------
        # Promotion decision
        # ----------------------------------------------------

        assert (
            cycle_3.promotion_decision
            is not None
        )

        assert (
            cycle_3.promotion_decision.promote
            is True
        )

        assert cycle_3.approval_requested is True

        # ----------------------------------------------------
        # V4 pending
        # ----------------------------------------------------

        candidate_v4 = registry.get_prompt(
            agent.id,
            cycle_3.candidate_version,
        )

        assert candidate_v4 is not None
        assert candidate_v4.approval_status == "pending"
        assert candidate_v4.active is False

        # ----------------------------------------------------
        # Human approves V4
        # ----------------------------------------------------

        promoted_v4 = registry.approve_prompt(
            agent_id=agent.id,
            candidate_version=candidate_v4.version,
            approved_by="human-reviewer",
            reason="Cycle 3 approved.",
        )

        assert promoted_v4.version == 4
        assert promoted_v4.active is True
        assert promoted_v4.approval_status == "approved"

        active = registry.get_active_prompt(agent.id)

        assert active is not None
        assert active.version == 4

        # ====================================================
        # VERIFY SCORE TREND
        # ====================================================

        scores = [
            cycle_1.candidate_evaluation.overall_score,
            cycle_2.candidate_evaluation.overall_score,
            cycle_3.candidate_evaluation.overall_score,
        ]

        # Expected:
        #
        # V2 = 28/30
        # V3 = 29/30
        # V4 = 30/30

        assert scores == [
            28 / 30,
            29 / 30,
            30 / 30,
        ]

        # ----------------------------------------------------
        # Score must never decrease.
        # ----------------------------------------------------

        for previous, current in zip(
            scores,
            scores[1:],
        ):
            assert current >= previous

        # ----------------------------------------------------
        # Every cycle must have improved.
        # ----------------------------------------------------

        assert scores[0] > 27 / 30
        assert scores[1] > scores[0]
        assert scores[2] > scores[1]

        # ====================================================
        # VERIFY FINAL PRODUCTION STATE BEFORE ROLLBACK
        # ====================================================

        active = registry.get_active_prompt(
            agent.id
        )

        assert active is not None
        assert active.version == 4
        assert active.prompt_text == "IMPROVED PROMPT V4"

        # ====================================================
        # ROLLBACK V4 -> V1
        # ====================================================

        rolled_back = registry.rollback(
            agent_id=agent.id,
            version=1,
            reason=(
                "Day 90 rollback verification: "
                "restore original production prompt."
            ),
            approved_by="operations-reviewer",
        )

        # ----------------------------------------------------
        # Verify rollback target
        # ----------------------------------------------------

        assert rolled_back.version == 1
        assert rolled_back.active is True

        # ----------------------------------------------------
        # Verify V1 is now production
        # ----------------------------------------------------

        active = registry.get_active_prompt(
            agent.id
        )

        assert active is not None
        assert active.version == 1
        assert active.prompt_text == "ORIGINAL PROMPT"

        # ----------------------------------------------------
        # V4 must no longer be active
        # ----------------------------------------------------

        v4 = registry.get_prompt(
            agent.id,
            4,
        )

        assert v4 is not None
        assert v4.active is False

        # ----------------------------------------------------
        # Intermediate versions remain preserved
        # ----------------------------------------------------

        v2 = registry.get_prompt(
            agent.id,
            2,
        )

        v3 = registry.get_prompt(
            agent.id,
            3,
        )

        assert v2 is not None
        assert v3 is not None

        assert v2.active is False
        assert v3.active is False

        # ====================================================
        # VERIFY CHANGELOG
        # ====================================================

        changelog = registry.get_changelog(
            agent.id
        )

        actions = [
            entry.action
            for entry in changelog
        ]

        # ----------------------------------------------------
        # Three approval requests
        # ----------------------------------------------------

        assert actions.count(
            "approval_requested"
        ) == 3

        # ----------------------------------------------------
        # Three human approvals
        # ----------------------------------------------------

        assert actions.count(
            "approval_granted"
        ) == 3

        # ----------------------------------------------------
        # Four promotions:
        #
        # V1 bootstrap
        # V2
        # V3
        # V4
        # ----------------------------------------------------

        assert actions.count(
            "promotion"
        ) == 4

        # ----------------------------------------------------
        # One rollback
        # ----------------------------------------------------

        assert actions.count(
            "rollback"
        ) == 1

        # ====================================================
        # VERIFY FINAL PRODUCTION STATE
        # ====================================================

        final_active = registry.get_active_prompt(
            agent.id
        )

        assert final_active is not None

        assert (
            final_active.version
            == baseline_prompt.version
        )

        assert (
            final_active.prompt_text
            == "ORIGINAL PROMPT"
        )

    finally:
        db.close()