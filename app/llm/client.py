import os

from dotenv import load_dotenv
from groq import Groq


load_dotenv()


class LLMClient:
    """
    Groq LLM client used by the self-improvement system.
    """

    def __init__(self):

        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError(
                "GROQ_API_KEY is not configured. "
                "Add it to the project's .env file."
            )

        self.client = Groq(
            api_key=api_key
        )

        self.model = os.getenv(
            "MODEL_NAME",
            "openai/gpt-oss-120b",
        )

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:

        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0.2,
            response_format={
                "type": "json_object"
            },
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError(
                "Groq returned an empty response."
            )

        return content