from app.evaluation.models import EvaluationCase
from app.evaluation.runner import EvaluationRunner
from app.improvement.tournament import TournamentRunner


def fake_answer_generator(
    prompt: str,
    question: str,
) -> str:

    if "improved" in prompt.lower():
        return "The expected answer is correct."

    return "The expected answer is correct."


def test_tournament_runs_baseline_and_candidate():

    # ---------------------------------------------------------
    # Small suite for unit testing.
    #
    # The real production tournament uses 30 cases.
    # ---------------------------------------------------------

    cases = [
        EvaluationCase(
            case_id="case_1",
            question="Test question",
            expected_answer=(
                "The expected answer is correct."
            ),
        ),
        EvaluationCase(
            case_id="case_2",
            question="Another question",
            expected_answer=(
                "The expected answer is correct."
            ),
        ),
    ]

    # ---------------------------------------------------------
    # Evaluation runner
    # ---------------------------------------------------------

    evaluator = EvaluationRunner(
        answer_generator=fake_answer_generator,
    )

    # ---------------------------------------------------------
    # Tournament runner
    #
    # required_case_count=2 is ONLY for this unit test.
    # Production defaults to 30.
    # ---------------------------------------------------------

    tournament = TournamentRunner(
        evaluation_runner=evaluator,
        required_case_count=2,
    )

    # ---------------------------------------------------------
    # Run tournament
    # ---------------------------------------------------------

    result = tournament.run(
        baseline_version=1,
        baseline_prompt="Original prompt",
        candidate_version=2,
        candidate_prompt="Improved prompt",
        cases=cases,
    )

    # ---------------------------------------------------------
    # Verify versions
    # ---------------------------------------------------------

    assert result.baseline_version == 1
    assert result.candidate_version == 2

    # ---------------------------------------------------------
    # Verify both prompts were evaluated against
    # the complete test suite.
    # ---------------------------------------------------------

    assert result.baseline.total_cases == 2
    assert result.candidate.total_cases == 2

    # ---------------------------------------------------------
    # Both prompts intentionally produce the same answer
    # in this test, so their scores should be identical.
    # ---------------------------------------------------------

    assert (
        result.baseline.overall_score
        == result.candidate.overall_score
    )

    # ---------------------------------------------------------
    # Verify score delta
    # ---------------------------------------------------------

    assert result.score_delta == 0.0


def test_tournament_rejects_wrong_case_count():

    cases = [
        EvaluationCase(
            case_id="case_1",
            question="Test question",
            expected_answer="Expected answer.",
        )
    ]

    evaluator = EvaluationRunner(
        answer_generator=fake_answer_generator,
    )

    tournament = TournamentRunner(
        evaluation_runner=evaluator,
        required_case_count=2,
    )

    try:
        tournament.run(
            baseline_version=1,
            baseline_prompt="Original prompt",
            candidate_version=2,
            candidate_prompt="Improved prompt",
            cases=cases,
        )

        assert False, (
            "Tournament should reject an incorrect "
            "number of regression cases."
        )

    except ValueError as exc:

        assert (
            "requires exactly 2 regression cases"
            in str(exc)
        )


def test_tournament_default_requires_30_cases():

    evaluator = EvaluationRunner(
        answer_generator=fake_answer_generator,
    )

    # No required_case_count supplied.
    # Therefore production default must be 30.
    tournament = TournamentRunner(
        evaluation_runner=evaluator,
    )

    assert (
        tournament.required_case_count
        == 30
    )