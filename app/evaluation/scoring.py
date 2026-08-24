from app.evaluation.models import CaseResult, EvaluationSummary


def calculate_summary(
    results: list[CaseResult],
) -> EvaluationSummary:

    if not results:
        raise ValueError(
            "Cannot calculate evaluation summary "
            "without results."
        )

    total = len(results)

    passed = sum(
        1
        for result in results
        if result.passed
    )

    failed = total - passed

    overall_score = sum(
        result.score
        for result in results
    ) / total

    faithfulness = sum(
        result.faithfulness_score
        for result in results
    ) / total

    relevancy = sum(
        result.relevancy_score
        for result in results
    ) / total

    correctness = sum(
        result.correctness_score
        for result in results
    ) / total

    return EvaluationSummary(
        total_cases=total,
        passed_cases=passed,
        failed_cases=failed,
        overall_score=round(
            overall_score,
            4,
        ),
        faithfulness_score=round(
            faithfulness,
            4,
        ),
        relevancy_score=round(
            relevancy,
            4,
        ),
        correctness_score=round(
            correctness,
            4,
        ),
        results=results,
    )