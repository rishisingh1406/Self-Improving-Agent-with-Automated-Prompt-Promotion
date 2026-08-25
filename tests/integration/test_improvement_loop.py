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

    # --------------------------------------------------------
    # Every improved prompt fixes the regression.
    # --------------------------------------------------------

    if "IMPROVED PROMPT" in prompt:
        return "The expected answer is correct."

    # --------------------------------------------------------
    # Original production prompt intentionally fails case_02.
    # --------------------------------------------------------

    if question == "Question 2":
        return "Wrong answer."

    return "The expected answer is correct."


# ============================================================
# BUILD EVALUATION SUITE
# ============================================================

def build_cases() -> list[EvaluationCase]:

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
                "Day 90 integration test for improvement "
                "cycles and rollback."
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
            # Actual evaluation is performed by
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

        active = registry.get_active_prompt(
            agent.id
        )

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

            # ------------------------------------------------
            # V1:
            #     29 / 30 = 0.9667
            #
            # V2:
            #     30 / 30 = 1.0
            #
            # Improvement:
            #     1.0 - 0.9667 = 0.0333
            #
            # 0.03 allows V2 to be promoted.
            # ------------------------------------------------

            promotion_policy=PromotionPolicy(
                min_improvement_margin=0.03,
            ),

            # One cycle per run.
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
            == 1
        )

        assert (
            cycle_1.baseline_evaluation.overall_score
            == 29 / 30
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
            cycle_1.candidate_evaluation.failed_cases
            == 0
        )

        assert (
            cycle_1.candidate_evaluation.overall_score
            == 1.0
        )

        assert (
            cycle_1.candidate_evaluation.overall_score
            > cycle_1.baseline_evaluation.overall_score
        )

        # ----------------------------------------------------
        # Promotion decision
        # ----------------------------------------------------

        assert cycle_1.promotion_decision is not None

        assert (
            cycle_1.promotion_decision.promote
            is True
        )

        assert cycle_1.approval_requested is True

        # ----------------------------------------------------
        # Candidate V2 is pending approval.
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

        # ====================================================
        # HUMAN APPROVES V2
        # ====================================================

        promoted_v2 = registry.approve_prompt(
            agent_id=agent.id,
            candidate_version=candidate_v2.version,
            approved_by="human-reviewer",
            reason="Cycle 1 approved.",
        )

        assert promoted_v2.version == 2
        assert promoted_v2.active is True
        assert (
            promoted_v2.approval_status
            == "approved"
        )

        active = registry.get_active_prompt(
            agent.id
        )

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
        # V2 is now perfect.
        #
        # Therefore there are no remaining failures.
        # ----------------------------------------------------

        assert cycle_2.baseline_version == 2

        assert (
            cycle_2.baseline_evaluation.failed_cases
            == 0
        )

        assert (
            cycle_2.baseline_evaluation.overall_score
            == 1.0
        )

        # ----------------------------------------------------
        # There should be no candidate because V2 is already
        # perfect and there is nothing to improve.
        # ----------------------------------------------------

        assert cycle_2.candidate is None
        assert cycle_2.candidate_version is None
        assert cycle_2.candidate_evaluation is None

        assert cycle_2.promotion_decision is None
        assert cycle_2.approval_requested is False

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
        # V2 remains the active production prompt because
        # there is still nothing to improve.
        # ----------------------------------------------------

        assert cycle_3.baseline_version == 2

        assert (
            cycle_3.baseline_evaluation.failed_cases
            == 0
        )

        assert (
            cycle_3.baseline_evaluation.overall_score
            == 1.0
        )

        assert cycle_3.candidate is None
        assert cycle_3.candidate_version is None
        assert cycle_3.candidate_evaluation is None

        assert cycle_3.promotion_decision is None
        assert cycle_3.approval_requested is False

        # ====================================================
        # VERIFY FINAL ACTIVE VERSION BEFORE ROLLBACK
        # ====================================================

        active = registry.get_active_prompt(
            agent.id
        )

        assert active is not None
        assert active.version == 2
        assert active.active is True

        # ====================================================
        # ROLLBACK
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
        # Verify rollback target.
        # ----------------------------------------------------

        assert rolled_back.version == 1
        assert rolled_back.active is True

        # ----------------------------------------------------
        # Verify V2 is no longer active.
        # ----------------------------------------------------

        active = registry.get_active_prompt(
            agent.id
        )

        assert active is not None
        assert active.version == 1

        v2 = registry.get_prompt(
            agent.id,
            2,
        )

        assert v2 is not None
        assert v2.active is False

        # ----------------------------------------------------
        # Verify V1 remains the original prompt.
        # ----------------------------------------------------

        assert (
            rolled_back.prompt_text
            == "ORIGINAL PROMPT"
        )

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

        # One candidate was generated and requested
        # for approval.

        assert actions.count(
            "approval_requested"
        ) == 1

        # One candidate was approved.

        assert actions.count(
            "approval_granted"
        ) == 1

        # Initial V1 promotion + V2 promotion.

        assert actions.count(
            "promotion"
        ) == 2

        # One rollback.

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