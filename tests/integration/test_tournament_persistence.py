from app.db.database import SessionLocal
from app.db.tournament_repository import (
    TournamentRepository,
)
from app.evaluation.models import EvaluationCase
from app.evaluation.runner import EvaluationRunner
from app.improvement.tournament import TournamentRunner


def fake_answer_generator(
    prompt: str,
    question: str,
) -> str:

    return "The expected answer is correct."


def test_tournament_persistence():

    cases = [
        EvaluationCase(
            case_id=f"case_{i:02d}",
            question=f"Question {i}",
            expected_answer=(
                "The expected answer is correct."
            ),
        )
        for i in range(1, 31)
    ]

    evaluator = EvaluationRunner(
        answer_generator=fake_answer_generator,
    )

    tournament_runner = TournamentRunner(
        evaluation_runner=evaluator,
    )

    tournament = tournament_runner.run(
        baseline_version=1,
        baseline_prompt="Production prompt",
        candidate_version=2,
        candidate_prompt="Candidate prompt",
        cases=cases,
    )

    assert tournament.baseline.total_cases == 30
    assert tournament.candidate.total_cases == 30

    db = SessionLocal()

    try:
        repository = TournamentRepository(db)

        tournament_id = repository.save_tournament(
            tournament
        )

        assert tournament_id is not None

    finally:
        db.close()