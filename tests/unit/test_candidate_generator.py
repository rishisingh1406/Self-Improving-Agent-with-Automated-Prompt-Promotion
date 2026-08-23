from app.improvement.candidate_generator import (
    CandidateGenerator,
)
from app.schemas.candidate import FailureCase


class FakeLLM:

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:

        return """
{
    "prompt_text": "You are a Knowledge Graph RAG agent. Always ground your answers in retrieved evidence.",
    "rationale": "The candidate adds explicit grounding instructions because the supplied failures show unsupported answers.",
    "targeted_failures": ["case_17", "case_23"],
    "expected_improvements": [
        "Improve retrieval grounding",
        "Reduce unsupported answers"
    ]
}
"""


def test_candidate_generation():

    failures = [
        FailureCase(
            case_id="case_17",
            input="What is entity X?",
            expected=(
                "Answer using retrieved "
                "knowledge graph evidence."
            ),
            actual=(
                "Entity X is a company."
            ),
            failure_reason=(
                "Answer was not grounded "
                "in retrieved evidence."
            ),
            metric="faithfulness",
        ),
        FailureCase(
            case_id="case_23",
            input="Explain entity Y.",
            expected=(
                "Use retrieved context "
                "before answering."
            ),
            actual=(
                "Entity Y is related to Z."
            ),
            failure_reason=(
                "Retrieved evidence was ignored."
            ),
            metric="faithfulness",
        ),
    ]

    generator = CandidateGenerator(
        llm_client=FakeLLM()
    )

    candidate = generator.generate(
        current_prompt=(
            "You are a Knowledge Graph RAG agent."
        ),
        failures=failures,
    )

    assert candidate.prompt_text

    assert candidate.rationale

    assert "case_17" in (
        candidate.targeted_failures
    )

    assert "case_23" in (
        candidate.targeted_failures
    )

    assert (
        "grounding"
        in candidate.expected_improvements[0].lower()
    )