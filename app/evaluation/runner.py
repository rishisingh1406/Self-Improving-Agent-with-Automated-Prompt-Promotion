from collections.abc import Callable

from app.evaluation.models import (
    CaseResult,
    EvaluationCase,
    EvaluationSummary,
)
from app.evaluation.scoring import (
    calculate_summary,
)


class EvaluationRunner:
    """
    Runs a prompt against the complete regression suite.

    The runner is responsible only for evaluating a single
    prompt and producing an EvaluationSummary.

    Promotion decisions are handled separately by the
    promotion decision engine.
    """

    def __init__(
        self,
        answer_generator: Callable[
            [str, str],
            str,
        ],
    ):
        self.answer_generator = answer_generator

    def run(
        self,
        prompt: str,
        cases: list[EvaluationCase],
    ) -> EvaluationSummary:
        """
        Evaluate a prompt against all regression cases.

        Returns:
            EvaluationSummary containing overall and
            sub-metric scores.
        """

        results: list[CaseResult] = []

        for case in cases:
            actual_answer = self.answer_generator(
                prompt,
                case.question,
            )

            result = self._evaluate_case(
                case,
                actual_answer,
            )

            results.append(result)

        return calculate_summary(results)

    @staticmethod
    def _evaluate_case(
        case: EvaluationCase,
        actual_answer: str,
    ) -> CaseResult:
        """
        Evaluate a single test case.

        Current evaluation strategy:
        - Case passes when the expected answer is contained
          in the generated answer, or vice versa.
        - The same pass/fail score is currently used for
          faithfulness, relevancy, and correctness.
        """

        expected = case.expected_answer.lower()
        actual = actual_answer.lower()

        passed = (
            expected in actual
            or actual in expected
        )

        score = 1.0 if passed else 0.0

        return CaseResult(
            case_id=case.case_id,
            passed=passed,
            score=score,
            faithfulness_score=score,
            relevancy_score=score,
            correctness_score=score,
            actual_answer=actual_answer,
            expected_answer=case.expected_answer,
            failure_reason=(
                None
                if passed
                else (
                    "Expected answer was not "
                    "supported by the generated answer."
                )
            ),
        )