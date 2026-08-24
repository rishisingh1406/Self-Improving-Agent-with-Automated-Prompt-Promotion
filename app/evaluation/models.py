from dataclasses import dataclass, field
from typing import Optional


@dataclass
class EvaluationCase:
    case_id: str
    question: str
    expected_answer: str
    context: str = ""


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    score: float

    faithfulness_score: float = 0.0
    relevancy_score: float = 0.0
    correctness_score: float = 0.0

    actual_answer: str = ""
    expected_answer: str = ""
    failure_reason: Optional[str] = None


@dataclass
class EvaluationSummary:
    total_cases: int
    passed_cases: int
    failed_cases: int

    overall_score: float

    faithfulness_score: float
    relevancy_score: float
    correctness_score: float

    results: list[CaseResult] = field(default_factory=list)