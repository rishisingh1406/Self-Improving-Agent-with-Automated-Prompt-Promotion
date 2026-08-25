from dataclasses import dataclass, field

from app.evaluation.models import (
    EvaluationCase,
    EvaluationSummary,
)
from app.evaluation.runner import EvaluationRunner
from app.improvement.candidate_generator import (
    CandidateGenerator,
)
from app.improvement.tournament import (
    TournamentRunner,
)
from app.promotion.decision import evaluate_promotion
from app.promotion.models import (
    PromotionDecision,
    PromotionPolicy,
)
from app.schemas.candidate import FailureCase


# ============================================================
# IMPROVEMENT CYCLE
# ============================================================


@dataclass
class ImprovementCycle:
    """
    Represents one complete self-improvement cycle.
    """

    baseline_version: int

    baseline_evaluation: EvaluationSummary

    candidate: object | None = None

    candidate_version: int | None = None

    candidate_evaluation: EvaluationSummary | None = None

    promotion_decision: PromotionDecision | None = None

    approval_requested: bool = False

    failures: list[FailureCase] = field(
        default_factory=list
    )


# ============================================================
# IMPROVEMENT RUN RESULT
# ============================================================


@dataclass
class ImprovementRunResult:
    """
    Result of the complete improvement process.
    """

    cycles: list[ImprovementCycle] = field(
        default_factory=list
    )

    completed: bool = False


# ============================================================
# IMPROVEMENT LOOP
# ============================================================


class ImprovementLoop:
    """
    Orchestrates the complete prompt improvement pipeline.

    Flow:

        Active Production Prompt
                ↓
        Evaluate Baseline
                ↓
        Extract Failures
                ↓
        Generate Candidate
                ↓
        Persist Candidate
                ↓
        Tournament
                ↓
        Promotion Policy
                ↓
        ┌───────────────┐
        │               │
       FAIL            PASS
        │               │
        ↓               ↓
       STOP       Request Approval
                        ↓
                     PENDING
                        ↓
                 Human Approval
                        ↓
                    Production

    IMPORTANT:

    This class NEVER automatically promotes a candidate.

    Human approval is required before production changes.
    """

    def __init__(
        self,
        registry,
        evaluation_runner: EvaluationRunner,
        candidate_generator: CandidateGenerator,
        tournament_runner: TournamentRunner,
        promotion_policy: PromotionPolicy | None = None,
        max_cycles: int = 3,
    ):
        if max_cycles <= 0:
            raise ValueError(
                "max_cycles must be greater than 0."
            )

        self.registry = registry
        self.evaluation_runner = evaluation_runner
        self.candidate_generator = candidate_generator
        self.tournament_runner = tournament_runner

        self.promotion_policy = (
            promotion_policy
            if promotion_policy is not None
            else PromotionPolicy()
        )

        self.max_cycles = max_cycles

    # ========================================================
    # RUN
    # ========================================================

    def run(
        self,
        agent_id,
        cases: list[EvaluationCase],
    ) -> ImprovementRunResult:
        """
        Execute the self-improvement workflow.

        The loop stops when:

        - No active prompt exists.
        - Baseline has no failures.
        - Candidate fails promotion policy.
        - Candidate passes and enters HITL approval.
        - max_cycles is reached.
        """

        result = ImprovementRunResult()

        for _ in range(self.max_cycles):

            # ------------------------------------------------
            # 1. Get production baseline
            # ------------------------------------------------

            baseline_prompt = (
                self.registry.get_active_prompt(
                    agent_id
                )
            )

            if baseline_prompt is None:
                raise ValueError(
                    "Cannot run improvement loop because "
                    "the agent has no active production prompt."
                )

            # ------------------------------------------------
            # 2. Evaluate production prompt
            # ------------------------------------------------

            baseline_evaluation = (
                self.evaluation_runner.run(
                    prompt=baseline_prompt.prompt_text,
                    cases=cases,
                )
            )

            # ------------------------------------------------
            # 3. Convert failed cases into FailureCase
            # ------------------------------------------------

            failures = self._extract_failures(
                evaluation=baseline_evaluation,
                cases=cases,
            )

            cycle = ImprovementCycle(
                baseline_version=baseline_prompt.version,
                baseline_evaluation=baseline_evaluation,
                failures=failures,
            )

            result.cycles.append(cycle)

            # ------------------------------------------------
            # 4. No failures = nothing to improve
            # ------------------------------------------------

            if not failures:
                result.completed = True
                break

            # ------------------------------------------------
            # 5. Generate targeted candidate
            # ------------------------------------------------

            candidate = (
                self.candidate_generator.generate(
                    current_prompt=(
                        baseline_prompt.prompt_text
                    ),
                    failures=failures,
                )
            )

            cycle.candidate = candidate

            # ------------------------------------------------
            # 6. Persist candidate
            # ------------------------------------------------

            candidate_prompt = (
                self.registry.create_prompt_version(
                    agent_id=agent_id,
                    prompt_text=candidate.prompt_text,
                    change_reason=candidate.rationale,
                    parent_version=(
                        baseline_prompt.version
                    ),
                    overall_score=None,
                    faithfulness_score=None,
                    relevancy_score=None,
                    correctness_score=None,
                )
            )

            cycle.candidate_version = (
                candidate_prompt.version
            )

            # ------------------------------------------------
            # 7. Run fair tournament
            #
            # Same cases.
            # Same evaluator.
            # Baseline vs candidate.
            # ------------------------------------------------

            tournament = (
                self.tournament_runner.run(
                    baseline_version=(
                        baseline_prompt.version
                    ),
                    baseline_prompt=(
                        baseline_prompt.prompt_text
                    ),
                    candidate_version=(
                        candidate_prompt.version
                    ),
                    candidate_prompt=(
                        candidate.prompt_text
                    ),
                    cases=cases,
                )
            )

            cycle.candidate_evaluation = (
                tournament.candidate
            )

            # ------------------------------------------------
            # 8. Persist candidate evaluation scores
            # ------------------------------------------------

            candidate_prompt.overall_score = (
                tournament.candidate.overall_score
            )

            candidate_prompt.faithfulness_score = (
                tournament.candidate.faithfulness_score
            )

            candidate_prompt.relevancy_score = (
                tournament.candidate.relevancy_score
            )

            candidate_prompt.correctness_score = (
                tournament.candidate.correctness_score
            )

            self.registry.db.commit()
            self.registry.db.refresh(
                candidate_prompt
            )

            # ------------------------------------------------
            # 9. Day 88 promotion policy
            # ------------------------------------------------

            decision = evaluate_promotion(
                baseline=tournament.baseline,
                candidate=tournament.candidate,
                policy=self.promotion_policy,
            )

            cycle.promotion_decision = decision

            # ------------------------------------------------
            # 10. Candidate failed policy
            # ------------------------------------------------

            if not decision.promote:
                result.completed = True
                break

            # ------------------------------------------------
            # 11. Day 89 HITL
            #
            # DO NOT PROMOTE.
            #
            # Candidate becomes pending approval.
            # ------------------------------------------------

            self.registry.request_approval(
                agent_id=agent_id,
                candidate_version=(
                    candidate_prompt.version
                ),
                decision=decision,
            )

            cycle.approval_requested = True

            # ------------------------------------------------
            # 12. STOP.
            #
            # Human must explicitly approve/reject.
            # ------------------------------------------------

            result.completed = True
            break

        else:
            result.completed = True

        return result

    # ========================================================
    # EXTRACT FAILURES
    # ========================================================

    @staticmethod
    def _extract_failures(
        evaluation: EvaluationSummary,
        cases: list[EvaluationCase],
    ) -> list[FailureCase]:
        """
        Convert failed CaseResults into FailureCases.

        EvaluationSummary contains CaseResult objects, while
        CandidateGenerator needs the original question/input.

        Therefore we map CaseResult.case_id back to the
        original EvaluationCase.
        """

        case_map = {
            case.case_id: case
            for case in cases
        }

        failures: list[FailureCase] = []

        for result in evaluation.results:

            if result.passed:
                continue

            case = case_map.get(
                result.case_id
            )

            if case is None:
                raise ValueError(
                    "Evaluation result references unknown "
                    f"case_id '{result.case_id}'."
                )

            failures.append(
                FailureCase(
                    case_id=result.case_id,
                    input=case.question,
                    expected=result.expected_answer,
                    actual=result.actual_answer,
                    failure_reason=(
                        result.failure_reason
                        or "Evaluation case failed."
                    ),
                    metric=(
                        ImprovementLoop._get_failure_metric(
                            result
                        )
                    ),
                )
            )

        return failures

    # ========================================================
    # FAILURE METRIC
    # ========================================================

    @staticmethod
    def _get_failure_metric(
        result,
    ) -> str | None:
        """
        Identify the metric associated with the failure.

        Current EvaluationRunner assigns the same score to
        faithfulness, relevancy, and correctness, but this
        method allows more specific evaluators later.
        """

        if result.faithfulness_score < 1.0:
            return "faithfulness"

        if result.relevancy_score < 1.0:
            return "relevancy"

        if result.correctness_score < 1.0:
            return "correctness"

        return None