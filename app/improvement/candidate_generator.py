import json

from app.llm.client import LLMClient
from app.schemas.candidate import (
    FailureCase,
    PromptCandidate,
)


class CandidateGenerator:
    """
    Generates targeted prompt candidates based on
    specific evaluation failures.
    """

    def __init__(
        self,
        llm_client: LLMClient,
    ):
        self.llm = llm_client

    def generate(
        self,
        current_prompt: str,
        failures: list[FailureCase],
    ) -> PromptCandidate:

        if not failures:
            raise ValueError(
                "Cannot generate a candidate "
                "without evaluation failures."
            )

        failure_payload = [
            {
                "case_id": failure.case_id,
                "input": failure.input,
                "expected": failure.expected,
                "actual": failure.actual,
                "failure_reason": (
                    failure.failure_reason
                ),
                "metric": failure.metric,
            }
            for failure in failures
        ]

        system_prompt = """
You are a prompt optimization engineer.

Your task is to improve an existing production
prompt based ONLY on concrete evaluation failures.

Rules:

1. Do not make random stylistic changes.
2. Preserve behavior that is already working.
3. Target the supplied failures specifically.
4. Do not invent evaluation results.
5. Do not remove useful instructions without evidence.
6. Produce a complete replacement prompt.
7. Explain why the changes should address the failures.

Return valid JSON with exactly these fields:

{
  "prompt_text": "...",
  "rationale": "...",
  "targeted_failures": ["case_id"],
  "expected_improvements": ["..."]
}
"""

        user_prompt = f"""
CURRENT PRODUCTION PROMPT:

{current_prompt}


FAILING EVALUATION CASES:

{json.dumps(
    failure_payload,
    indent=2
)}


Generate a targeted revision of the current
production prompt.
"""

        raw_response = self.llm.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

        try:
            data = json.loads(
                raw_response
            )

        except json.JSONDecodeError as exc:
            raise ValueError(
                "LLM returned invalid JSON."
            ) from exc

        return PromptCandidate(
            **data
        )