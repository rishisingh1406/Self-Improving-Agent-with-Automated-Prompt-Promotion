from dataclasses import dataclass, field

from app.db.repositories import PromptRegistry
from app.evaluation.models import (
    EvaluationCase,
    EvaluationSummary,
)
from app.evaluation.runner import EvaluationRunner
from app.improvement.candidate_generator import CandidateGenerator
from app.improvement.tournament import TournamentRunner
from app.promotion.decision import evaluate_promotion
from app.promotion.models import (
    PromotionDecision,
    PromotionPolicy,
)
from app.schemas.candidate import (
    FailureCase,
    PromptCandidate,
)


@dataclass
class ImprovementCycleResult:
    """
    Result of one prompt improvement cycle.
    """

    cycle_number: int
    baseline_version: int

    baseline_evaluation: EvaluationSummary

    candidate_version: int | None = None
    candidate: PromptCandidate | None = None
    candidate_evaluation: EvaluationSummary | None = None

    promotion_decision: PromotionDecision | None = None

    approval_requested: bool = False
    stopped_reason: str = ""


@dataclass
class ImprovementRunResult:
    """
    Complete result of a bounded prompt improvement run.
    """

    agent_id: object
    cycles: list[ImprovementCycleResult] = field(
        default_factory=list
    )

    completed: bool = False
    stopped_reason: str = ""


class ImprovementLoop:
    """
    Orchestrates bounded self-improvement cycles.

    Responsibilities:

    1. Evaluate the active production prompt.
    2. Extract concrete evaluation failures.
    3. Convert failures into CandidateGenerator input.
    4. Generate a targeted candidate prompt.
    5. Persist the candidate as a new prompt version.
    6. Run a baseline-vs-candidate tournament.
    7. Apply the existing Day 88 promotion policy.
    8. If the candidate passes, create a Day 89
       human-approval request.
    9. Never bypass the human approval gate.
    10. Never automatically activate a candidate.

    A run is bounded by max_cycles.
    """

    DEFAULT_MAX_CYCLES = 3

    def __init__(
        self,
        registry: PromptRegistry,
        evaluation_runner: EvaluationRunner,
        candidate_generator: CandidateGenerator,
        tournament_runner: TournamentRunner,
        promotion_policy: PromotionPolicy | None = None,
        max_cycles: int = DEFAULT_MAX_CYCLES,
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

    def run(
        self,
        agent_id,
        cases: list[EvaluationCase],
    ) -> ImprovementRunResult:
        """
        Run bounded prompt improvement cycles.

        The active production prompt is used as the baseline.

        A successful candidate is NOT automatically promoted.
        Instead, Day 89 human approval is requested.

        The run therefore stops after requesting approval.
        """

        if not cases:
            raise ValueError(
                "Improvement loop requires at least "
                "one evaluation case."
            )

        active_prompt = self.registry.get_active_prompt(
            agent_id
        )

        if active_prompt is None:
            raise ValueError(
                "Cannot start improvement loop because "
                "no active prompt exists."
            )

        run_result = ImprovementRunResult(
            agent_id=agent_id
        )

        for cycle_number in range(
            1,
            self.max_cycles + 1,
        ):
            cycle_result = self._run_cycle(
                cycle_number=cycle_number,
                agent_id=agent_id,
                active_prompt=active_prompt,
                cases=cases,
            )

            run_result.cycles.append(
                cycle_result
            )

            # -------------------------------------------------
            # Candidate entered human approval workflow.
            #
            # Production cannot change until a human approves.
            # -------------------------------------------------

            if cycle_result.approval_requested:
                run_result.completed = True
                run_result.stopped_reason = (
                    "Candidate passed the promotion policy "
                    "and is awaiting human approval."
                )
                break

            # -------------------------------------------------
            # No failures means there is nothing to improve.
            # -------------------------------------------------

            if (
                cycle_result.candidate_version is None
                and cycle_result.stopped_reason
                == "No evaluation failures found."
            ):
                run_result.completed = True
                run_result.stopped_reason = (
                    "Active prompt passed the regression suite."
                )
                break

            # -------------------------------------------------
            # Candidate failed promotion policy.
            #
            # It remains inactive. Since it cannot become the
            # new baseline, the next cycle would generate from
            # the same production prompt.
            #
            # We therefore stop rather than repeatedly generating
            # candidates from the same unchanged baseline.
            # -------------------------------------------------

            if (
                cycle_result.promotion_decision is not None
                and not cycle_result.promotion_decision.promote
            ):
                run_result.completed = True
                run_result.stopped_reason = (
                    "Candidate failed the promotion policy."
                )
                break

        else:
            run_result.completed = True
            run_result.stopped_reason = (
                f"Reached maximum of {self.max_cycles} "
                "improvement cycles."
            )

        return run_result

    def _run_cycle(
        self,
        cycle_number: int,
        agent_id,
        active_prompt,
        cases: list[EvaluationCase],
    ) -> ImprovementCycleResult:
        """
        Execute one improvement cycle.
        """

        baseline_evaluation = (
            self.evaluation_runner.run(
                prompt=active_prompt.prompt_text,
                cases=cases,
            )
        )

        cycle_result = ImprovementCycleResult(
            cycle_number=cycle_number,
            baseline_version=active_prompt.version,
            baseline_evaluation=baseline_evaluation,
        )

        # -----------------------------------------------------
        # 1. Extract failures.
        # -----------------------------------------------------

        failures = self._build_failure_cases(
            cases=cases,
            summary=baseline_evaluation,
        )

        if not failures:
            cycle_result.stopped_reason = (
                "No evaluation failures found."
            )
            return cycle_result

        # -----------------------------------------------------
        # 2. Generate targeted candidate.
        # -----------------------------------------------------

        candidate = (
            self.candidate_generator.generate(
                current_prompt=active_prompt.prompt_text,
                failures=failures,
            )
        )

        cycle_result.candidate = candidate

        # -----------------------------------------------------
        # 3. Persist candidate as a new version.
        #
        # Scores are not known yet, so they are initially None.
        # -----------------------------------------------------

        candidate_prompt = (
            self.registry.create_prompt_version(
                agent_id=agent_id,
                prompt_text=candidate.prompt_text,
                change_reason=candidate.rationale,
                parent_version=active_prompt.version,
            )
        )

        cycle_result.candidate_version = (
            candidate_prompt.version
        )

        # -----------------------------------------------------
        # 4. Run fair baseline-vs-candidate tournament.
        # -----------------------------------------------------

        tournament = self.tournament_runner.run(
            baseline_version=active_prompt.version,
            baseline_prompt=active_prompt.prompt_text,
            candidate_version=candidate_prompt.version,
            candidate_prompt=candidate.prompt_text,
            cases=cases,
        )

        cycle_result.candidate_evaluation = (
            tournament.candidate
        )

        # -----------------------------------------------------
        # 5. Persist candidate evaluation scores.
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # 6. Apply existing Day 88 promotion policy.
        #
        # Use the actual tournament baseline/candidate
        # evaluations rather than re-evaluating them.
        # -----------------------------------------------------

        decision = evaluate_promotion(
            baseline=tournament.baseline,
            candidate=tournament.candidate,
            policy=self.promotion_policy,
        )

        cycle_result.promotion_decision = decision

        # -----------------------------------------------------
        # 7. Candidate failed promotion policy.
        # -----------------------------------------------------

        if not decision.promote:
            cycle_result.stopped_reason = (
                "Candidate failed the promotion policy."
            )
            return cycle_result

        # -----------------------------------------------------
        # 8. Candidate passed Day 88.
        #
        # Day 89 requires human approval.
        # This does NOT activate the candidate.
        # -----------------------------------------------------

        self.registry.request_approval(
            agent_id=agent_id,
            candidate_version=candidate_prompt.version,
            decision=decision,
        )

        cycle_result.approval_requested = True
        cycle_result.stopped_reason = (
            "Candidate passed promotion policy and "
            "human approval was requested."
        )

        return cycle_result

    @staticmethod
    def _build_failure_cases(
        cases: list[EvaluationCase],
        summary: EvaluationSummary,
    ) -> list[FailureCase]:
        """
        Convert evaluation-layer CaseResults into the
        FailureCase schema expected by CandidateGenerator.

        EvaluationCase provides the original input/question.

        CaseResult provides the generated answer,
        expected answer, and failure reason.
        """

        cases_by_id = {
            case.case_id: case
            for case in cases
        }

        failures: list[FailureCase] = []

        for result in summary.results:
            if result.passed:
                continue

            case = cases_by_id.get(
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
                    metric=ImprovementLoop._infer_failure_metric(
                        result
                    ),
                )
            )

        return failures

    @staticmethod
    def _infer_failure_metric(
        result,
    ) -> str | None:
        """
        Identify the first metric that failed.

        The current evaluator assigns the same score to all
        three metrics, so this primarily provides useful
        metadata for CandidateGenerator.

        Returns None when no metric can be identified.
        """

        if result.faithfulness_score < 1.0:
            return "faithfulness_score"

        if result.relevancy_score < 1.0:
            return "relevancy_score"

        if result.correctness_score < 1.0:
            return "correctness_score"

        return None