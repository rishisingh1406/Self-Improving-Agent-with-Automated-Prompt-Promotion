from dataclasses import dataclass, field


@dataclass
class PromotionPolicy:
    """
    Defines the rules a candidate prompt must satisfy
    before it can be promoted.
    """

    min_improvement_margin: float = 0.05


@dataclass
class PromotionDecision:
    """
    Result of comparing a candidate prompt against
    the current baseline prompt.
    """

    promote: bool

    baseline_score: float
    candidate_score: float
    improvement_margin: float

    regressions: dict[str, float] = field(
        default_factory=dict
    )

    reason: str = ""