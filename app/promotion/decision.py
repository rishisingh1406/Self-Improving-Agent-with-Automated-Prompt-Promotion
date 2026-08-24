from app.evaluation.models import EvaluationSummary

from app.promotion.models import (
    PromotionDecision,
    PromotionPolicy,
)


def evaluate_promotion(
    baseline: EvaluationSummary,
    candidate: EvaluationSummary,
    policy: PromotionPolicy,
) -> PromotionDecision:
    """
    Compare a candidate evaluation against the baseline.

    Promotion is allowed only when:

    1. Candidate beats the baseline by at least the
       configured improvement margin.
    2. No individual sub-metric regresses.
    """

    improvement_margin = (
        candidate.overall_score
        - baseline.overall_score
    )

    regressions: dict[str, float] = {}

    metrics = {
        "faithfulness_score": (
            baseline.faithfulness_score,
            candidate.faithfulness_score,
        ),
        "relevancy_score": (
            baseline.relevancy_score,
            candidate.relevancy_score,
        ),
        "correctness_score": (
            baseline.correctness_score,
            candidate.correctness_score,
        ),
    }

    for metric_name, (
        baseline_value,
        candidate_value,
    ) in metrics.items():

        if candidate_value < baseline_value:
            regressions[metric_name] = (
                candidate_value - baseline_value
            )

    margin_met = (
        improvement_margin
        >= policy.min_improvement_margin
    )

    no_regressions = len(regressions) == 0

    promote = margin_met and no_regressions

    if promote:
        reason = (
            "Candidate beats the baseline by the required "
            "improvement margin and has no sub-metric "
            "regressions."
        )

    elif not margin_met and regressions:
        reason = (
            "Candidate does not meet the required "
            "improvement margin and has sub-metric "
            "regressions."
        )

    elif not margin_met:
        reason = (
            "Candidate does not meet the required "
            f"improvement margin of "
            f"{policy.min_improvement_margin:.4f}."
        )

    else:
        reason = (
            "Candidate has one or more sub-metric "
            "regressions."
        )

    return PromotionDecision(
        promote=promote,
        baseline_score=baseline.overall_score,
        candidate_score=candidate.overall_score,
        improvement_margin=improvement_margin,
        regressions=regressions,
        reason=reason,
    )