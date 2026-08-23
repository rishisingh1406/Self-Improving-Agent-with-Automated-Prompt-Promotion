from app.db.database import SessionLocal
from app.db.repositories import PromptRegistry

from app.improvement.candidate_generator import (
    CandidateGenerator,
)
from app.llm.client import LLMClient
from app.schemas.candidate import FailureCase


def main():

    db = SessionLocal()

    try:

        registry = PromptRegistry(db)

        agent = registry.get_agent(
            "knowledge-graph-rag"
        )

        if agent is None:
            raise ValueError(
                "knowledge-graph-rag agent "
                "does not exist."
            )

        active_prompt = (
            registry.get_active_prompt(
                agent.id
            )
        )

        if active_prompt is None:
            raise ValueError(
                "No active production prompt found."
            )

        failures = [

            FailureCase(
                case_id="case_17",
                input=(
                    "What is the relationship "
                    "between A and B?"
                ),
                expected=(
                    "Answer using retrieved "
                    "knowledge graph evidence."
                ),
                actual=(
                    "A and B are related."
                ),
                failure_reason=(
                    "The answer was not grounded "
                    "in retrieved evidence."
                ),
                metric="faithfulness",
            ),

            FailureCase(
                case_id="case_23",
                input=(
                    "Explain entity X."
                ),
                expected=(
                    "Use retrieved context "
                    "before answering."
                ),
                actual=(
                    "Entity X is a company."
                ),
                failure_reason=(
                    "The model ignored retrieved "
                    "context."
                ),
                metric="faithfulness",
            ),

        ]

        generator = CandidateGenerator(
            llm_client=LLMClient()
        )

        candidate = generator.generate(
            current_prompt=(
                active_prompt.prompt_text
            ),
            failures=failures,
        )

        print("\n" + "=" * 60)
        print("GENERATED PROMPT CANDIDATE")
        print("=" * 60)

        print("\nCandidate prompt:\n")
        print(candidate.prompt_text)

        print("\nRationale:\n")
        print(candidate.rationale)

        print("\nTargeted failures:\n")

        for failure in candidate.targeted_failures:
            print(f"  - {failure}")

        print("\nExpected improvements:\n")

        for improvement in (
            candidate.expected_improvements
        ):
            print(
                f"  - {improvement}"
            )

        print("\n" + "=" * 60)

    finally:
        db.close()


if __name__ == "__main__":
    main()