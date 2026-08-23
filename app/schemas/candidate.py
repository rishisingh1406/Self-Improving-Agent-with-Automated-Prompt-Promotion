from pydantic import BaseModel, Field


class FailureCase(BaseModel):
    case_id: str
    input: str
    expected: str
    actual: str
    failure_reason: str
    metric: str | None = None


class PromptCandidate(BaseModel):
    prompt_text: str = Field(
        min_length=1
    )

    rationale: str = Field(
        min_length=1
    )

    targeted_failures: list[str]

    expected_improvements: list[str]