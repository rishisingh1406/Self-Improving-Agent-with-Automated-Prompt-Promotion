from app.db.database import SessionLocal
from app.db.repositories import PromptRegistry
from app.db.tournament_repository import (
    TournamentRepository,
)
from app.evaluation.models import EvaluationCase
from app.evaluation.runner import EvaluationRunner
from app.improvement.tournament import TournamentRunner


def answer_generator(
    prompt: str,
    question: str,
) -> str:

    # Day 87 evaluation adapter.
    #
    # This function will later call the actual
    # Knowledge Graph RAG service.
    #
    # The tournament infrastructure does not care
    # where the answer comes from.

    return (
        f"Prompt: {prompt}\n"
        f"Question: {question}"
    )


def main():

    db = SessionLocal()

    try:

        registry = PromptRegistry(db)

        agent = registry.get_agent(
            "knowledge-graph-rag"
        )

        if agent is None:
            raise RuntimeError(
                "knowledge-graph-rag agent not found."
            )

        baseline = registry.get_active_prompt(
            agent.id
        )

        if baseline is None:
            raise RuntimeError(
                "No active production prompt found."
            )

        cases = [
            EvaluationCase(
                case_id=f"case_{i:02d}",
                question=f"Regression question {i}",
                expected_answer=(
                    "Expected grounded answer."
                ),
            )
            for i in range(1, 31)
        ]

        candidate_version = (
            baseline.version + 1
        )

        candidate = registry.get_prompt_by_version(
            agent.id,
            candidate_version,
        )

        if candidate is None:
            raise RuntimeError(
                f"Candidate v{candidate_version} "
                "not found."
            )

        evaluator = EvaluationRunner(
            answer_generator=answer_generator,
        )

        tournament_runner = TournamentRunner(
            evaluation_runner=evaluator,
        )

        tournament = tournament_runner.run(
            baseline_version=baseline.version,
            baseline_prompt=baseline.prompt_text,
            candidate_version=candidate.version,
            candidate_prompt=candidate.prompt_text,
            cases=cases,
        )

        repository = TournamentRepository(db)

        tournament_id = repository.save_tournament(
            tournament
        )

        print()
        print("=" * 60)
        print("TOURNAMENT COMPLETE")
        print("=" * 60)

        print(
            f"Tournament ID: {tournament_id}"
        )

        print(
            f"Baseline: v{tournament.baseline_version}"
        )

        print(
            f"Candidate: v{tournament.candidate_version}"
        )

        print(
            f"Cases: {tournament.baseline.total_cases}"
        )

        print(
            f"Baseline score: "
            f"{tournament.baseline.overall_score:.4f}"
        )

        print(
            f"Candidate score: "
            f"{tournament.candidate.overall_score:.4f}"
        )

        print(
            f"Score delta: "
            f"{tournament.score_delta:+.4f}"
        )

        print("=" * 60)

    finally:
        db.close()


if __name__ == "__main__":
    main()