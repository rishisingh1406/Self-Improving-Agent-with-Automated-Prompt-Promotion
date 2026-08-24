from dataclasses import dataclass

from app.evaluation.models import EvaluationSummary
from app.evaluation.runner import EvaluationRunner


@dataclass
class TournamentResult:
    """
    Result of comparing a baseline prompt against
    a candidate prompt on the same evaluation suite.
    """

    baseline_version: int
    candidate_version: int

    baseline: EvaluationSummary
    candidate: EvaluationSummary

    @property
    def score_delta(self) -> float:
        """
        Difference between candidate and baseline
        overall scores.

        Positive  -> candidate improved
        Zero      -> no change
        Negative  -> candidate regressed
        """

        return round(
            self.candidate.overall_score
            - self.baseline.overall_score,
            4,
        )


class TournamentRunner:
    """
    Runs a fair prompt tournament.

    The baseline and candidate are evaluated against
    the exact same regression cases.

    Production tournaments use 30 cases by default.
    A smaller case count can be explicitly configured
    for unit tests.
    """

    DEFAULT_CASE_COUNT = 30

    def __init__(
        self,
        evaluation_runner: EvaluationRunner,
        required_case_count: int = DEFAULT_CASE_COUNT,
    ):
        if required_case_count <= 0:
            raise ValueError(
                "required_case_count must be greater than 0."
            )

        self.evaluation_runner = evaluation_runner
        self.required_case_count = required_case_count

    def run(
        self,
        baseline_version: int,
        baseline_prompt: str,
        candidate_version: int,
        candidate_prompt: str,
        cases,
    ) -> TournamentResult:
        """
        Evaluate baseline and candidate against the same
        regression suite.

        Both prompts receive exactly the same cases so that
        their scores are directly comparable.
        """

        if len(cases) != self.required_case_count:
            raise ValueError(
                "Tournament requires exactly "
                f"{self.required_case_count} regression cases; "
                f"received {len(cases)}."
            )

        # -----------------------------------------------------
        # 1. Evaluate production baseline
        # -----------------------------------------------------

        baseline_result = self.evaluation_runner.run(
            prompt=baseline_prompt,
            cases=cases,
        )

        # -----------------------------------------------------
        # 2. Evaluate candidate
        # -----------------------------------------------------

        candidate_result = self.evaluation_runner.run(
            prompt=candidate_prompt,
            cases=cases,
        )

        # -----------------------------------------------------
        # 3. Return comparable tournament result
        # -----------------------------------------------------

        return TournamentResult(
            baseline_version=baseline_version,
            candidate_version=candidate_version,
            baseline=baseline_result,
            candidate=candidate_result,
        )