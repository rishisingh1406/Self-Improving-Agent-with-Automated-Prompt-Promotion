from sqlalchemy import text


class TournamentRepository:

    def __init__(self, db):
        self.db = db

    def save_tournament(
        self,
        tournament,
    ):
        result = self.db.execute(
            text(
                """
                INSERT INTO tournaments (
                    baseline_version,
                    candidate_version,
                    total_cases,

                    baseline_score,
                    candidate_score,

                    baseline_faithfulness_score,
                    candidate_faithfulness_score,

                    baseline_relevancy_score,
                    candidate_relevancy_score,

                    baseline_correctness_score,
                    candidate_correctness_score
                )
                VALUES (
                    :baseline_version,
                    :candidate_version,
                    :total_cases,

                    :baseline_score,
                    :candidate_score,

                    :baseline_faithfulness,
                    :candidate_faithfulness,

                    :baseline_relevancy,
                    :candidate_relevancy,

                    :baseline_correctness,
                    :candidate_correctness
                )
                RETURNING id
                """
            ),
            {
                "baseline_version": (
                    tournament.baseline_version
                ),
                "candidate_version": (
                    tournament.candidate_version
                ),
                "total_cases": (
                    tournament.baseline.total_cases
                ),

                "baseline_score": (
                    tournament.baseline.overall_score
                ),
                "candidate_score": (
                    tournament.candidate.overall_score
                ),

                "baseline_faithfulness": (
                    tournament.baseline.faithfulness_score
                ),
                "candidate_faithfulness": (
                    tournament.candidate.faithfulness_score
                ),

                "baseline_relevancy": (
                    tournament.baseline.relevancy_score
                ),
                "candidate_relevancy": (
                    tournament.candidate.relevancy_score
                ),

                "baseline_correctness": (
                    tournament.baseline.correctness_score
                ),
                "candidate_correctness": (
                    tournament.candidate.correctness_score
                ),
            },
        )

        tournament_id = result.scalar_one()

        self._save_case_results(
            tournament_id,
            tournament.baseline_version,
            tournament.baseline.results,
        )

        self._save_case_results(
            tournament_id,
            tournament.candidate_version,
            tournament.candidate.results,
        )

        self.db.commit()

        return tournament_id

    def _save_case_results(
        self,
        tournament_id,
        prompt_version,
        results,
    ):
        for result in results:

            self.db.execute(
                text(
                    """
                    INSERT INTO tournament_case_results (
                        tournament_id,
                        prompt_version,
                        case_id,
                        passed,
                        score,
                        faithfulness_score,
                        relevancy_score,
                        correctness_score,
                        actual_answer,
                        expected_answer,
                        failure_reason
                    )
                    VALUES (
                        :tournament_id,
                        :prompt_version,
                        :case_id,
                        :passed,
                        :score,
                        :faithfulness,
                        :relevancy,
                        :correctness,
                        :actual_answer,
                        :expected_answer,
                        :failure_reason
                    )
                    """
                ),
                {
                    "tournament_id": tournament_id,
                    "prompt_version": prompt_version,
                    "case_id": result.case_id,
                    "passed": result.passed,
                    "score": result.score,
                    "faithfulness": (
                        result.faithfulness_score
                    ),
                    "relevancy": (
                        result.relevancy_score
                    ),
                    "correctness": (
                        result.correctness_score
                    ),
                    "actual_answer": (
                        result.actual_answer
                    ),
                    "expected_answer": (
                        result.expected_answer
                    ),
                    "failure_reason": (
                        result.failure_reason
                    ),
                },
            )
            