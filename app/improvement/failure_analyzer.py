from collections import Counter

from app.schemas.candidate import FailureCase


class FailureAnalyzer:
    """
    Analyzes failed evaluation cases and identifies
    recurring failure patterns.
    """

    def analyze(
        self,
        failures: list[FailureCase],
    ) -> dict:

        if not failures:
            return {
                "total_failures": 0,
                "metric_distribution": {},
                "failure_summary": [],
            }

        metric_counts = Counter(
            failure.metric
            for failure in failures
            if failure.metric
        )

        failure_summary = []

        for failure in failures:
            failure_summary.append(
                {
                    "case_id": failure.case_id,
                    "metric": failure.metric,
                    "failure_reason": (
                        failure.failure_reason
                    ),
                }
            )

        return {
            "total_failures": len(failures),
            "metric_distribution": dict(
                metric_counts
            ),
            "failure_summary": failure_summary,
        }