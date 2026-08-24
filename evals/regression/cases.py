from app.evaluation.models import EvaluationCase


REGRESSION_CASES = [
    EvaluationCase(
        case_id="case_01",
        question="Who founded Apple?",
        expected_answer=(
            "Apple was founded by Steve Jobs, "
            "Steve Wozniak, and Ronald Wayne."
        ),
        context=(
            "Steve Jobs, Steve Wozniak, and Ronald Wayne "
            "founded Apple in 1976."
        ),
    ),

    EvaluationCase(
        case_id="case_02",
        question="Who is the CEO of Microsoft?",
        expected_answer=(
            "Satya Nadella is the CEO of Microsoft."
        ),
        context=(
            "Satya Nadella is the chairman and CEO of Microsoft."
        ),
    ),

    EvaluationCase(
        case_id="case_03",
        question="What is the capital of France?",
        expected_answer=(
            "Paris is the capital of France."
        ),
        context="Paris is the capital of France.",
    ),

    EvaluationCase(
        case_id="case_04",
        question="Which company developed Android?",
        expected_answer=(
            "Google developed Android."
        ),
        context=(
            "Google develops and maintains the Android "
            "operating system."
        ),
    ),

    EvaluationCase(
        case_id="case_05",
        question=(
            "What programming language was created "
            "by Guido van Rossum?"
        ),
        expected_answer=(
            "Python was created by Guido van Rossum."
        ),
        context="Guido van Rossum created Python.",
    ),

    EvaluationCase(
        case_id="case_06",
        question="What is the capital of Japan?",
        expected_answer=(
            "Tokyo is the capital of Japan."
        ),
        context="Tokyo is the capital city of Japan.",
    ),

    EvaluationCase(
        case_id="case_07",
        question="Who founded Microsoft?",
        expected_answer=(
            "Bill Gates and Paul Allen founded Microsoft."
        ),
        context=(
            "Bill Gates and Paul Allen founded Microsoft in 1975."
        ),
    ),

    EvaluationCase(
        case_id="case_08",
        question="What company created the iPhone?",
        expected_answer="Apple created the iPhone.",
        context="Apple designed and developed the iPhone.",
    ),

    EvaluationCase(
        case_id="case_09",
        question="Who developed the Linux kernel?",
        expected_answer=(
            "Linus Torvalds created the Linux kernel."
        ),
        context="Linus Torvalds created the Linux kernel.",
    ),

    EvaluationCase(
        case_id="case_10",
        question="What is the capital of India?",
        expected_answer=(
            "New Delhi is the capital of India."
        ),
        context="New Delhi is the capital of India.",
    ),

    EvaluationCase(
        case_id="case_11",
        question="Who wrote Harry Potter?",
        expected_answer="J. K. Rowling wrote Harry Potter.",
        context=(
            "J. K. Rowling wrote the Harry Potter series."
        ),
    ),

    EvaluationCase(
        case_id="case_12",
        question="What company owns YouTube?",
        expected_answer="Google owns YouTube.",
        context="YouTube is owned by Google.",
    ),

    EvaluationCase(
        case_id="case_13",
        question="Who founded Amazon?",
        expected_answer="Jeff Bezos founded Amazon.",
        context="Jeff Bezos founded Amazon.",
    ),

    EvaluationCase(
        case_id="case_14",
        question="What is the capital of Germany?",
        expected_answer="Berlin is the capital of Germany.",
        context="Berlin is the capital city of Germany.",
    ),

    EvaluationCase(
        case_id="case_15",
        question="Who created the C programming language?",
        expected_answer="Dennis Ritchie created C.",
        context=(
            "Dennis Ritchie developed the C programming language."
        ),
    ),

    EvaluationCase(
        case_id="case_16",
        question="What company developed Windows?",
        expected_answer="Microsoft developed Windows.",
        context=(
            "Microsoft develops the Windows operating system."
        ),
    ),

    EvaluationCase(
        case_id="case_17",
        question=(
            "What evidence identifies Steve Jobs "
            "as an Apple founder?"
        ),
        expected_answer=(
            "The retrieved evidence identifies Steve Jobs "
            "as a founder of Apple."
        ),
        context=(
            "Steve Jobs is listed as one of Apple's founders."
        ),
    ),

    EvaluationCase(
        case_id="case_18",
        question="Who founded Tesla?",
        expected_answer=(
            "Tesla was founded by Martin Eberhard "
            "and Marc Tarpenning."
        ),
        context=(
            "Martin Eberhard and Marc Tarpenning founded Tesla."
        ),
    ),

    EvaluationCase(
        case_id="case_19",
        question="What is the capital of Italy?",
        expected_answer="Rome is the capital of Italy.",
        context="Rome is the capital of Italy.",
    ),

    EvaluationCase(
        case_id="case_20",
        question="Who created JavaScript?",
        expected_answer="Brendan Eich created JavaScript.",
        context="Brendan Eich created JavaScript.",
    ),

    EvaluationCase(
        case_id="case_21",
        question="Who founded Facebook?",
        expected_answer=(
            "Mark Zuckerberg and his co-founders "
            "founded Facebook."
        ),
        context=(
            "Mark Zuckerberg, Eduardo Saverin, "
            "Andrew McCollum, Dustin Moskovitz, "
            "and Chris Hughes founded Facebook."
        ),
    ),

    EvaluationCase(
        case_id="case_22",
        question="What company owns Instagram?",
        expected_answer="Meta owns Instagram.",
        context="Instagram is owned by Meta Platforms.",
    ),

    EvaluationCase(
        case_id="case_23",
        question=(
            "What evidence supports the claim "
            "about Instagram ownership?"
        ),
        expected_answer=(
            "The retrieved evidence states that "
            "Instagram is owned by Meta Platforms."
        ),
        context="Meta Platforms owns Instagram.",
    ),

    EvaluationCase(
        case_id="case_24",
        question="Who developed React?",
        expected_answer="Facebook developed React.",
        context=(
            "React was created by Facebook engineers."
        ),
    ),

    EvaluationCase(
        case_id="case_25",
        question="What is the capital of Canada?",
        expected_answer="Ottawa is the capital of Canada.",
        context="Ottawa is the capital of Canada.",
    ),

    EvaluationCase(
        case_id="case_26",
        question="Who created the Go programming language?",
        expected_answer=(
            "Go was created by Robert Griesemer, "
            "Rob Pike, and Ken Thompson."
        ),
        context=(
            "Robert Griesemer, Rob Pike, and Ken Thompson "
            "created Go."
        ),
    ),

    EvaluationCase(
        case_id="case_27",
        question="Who founded SpaceX?",
        expected_answer="Elon Musk founded SpaceX.",
        context="Elon Musk founded SpaceX in 2002.",
    ),

    EvaluationCase(
        case_id="case_28",
        question="What is the capital of Australia?",
        expected_answer=(
            "Canberra is the capital of Australia."
        ),
        context="Canberra is the capital of Australia.",
    ),

    EvaluationCase(
        case_id="case_29",
        question="Who developed Kubernetes?",
        expected_answer=(
            "Google originally developed Kubernetes."
        ),
        context=(
            "Google developed Kubernetes and later donated "
            "it to the Cloud Native Computing Foundation."
        ),
    ),

    EvaluationCase(
        case_id="case_30",
        question="Who created the Rust programming language?",
        expected_answer=(
            "Graydon Hoare originally created Rust."
        ),
        context=(
            "Graydon Hoare originally created "
            "the Rust programming language."
        ),
    ),
]


def get_regression_cases() -> list[EvaluationCase]:
    if len(REGRESSION_CASES) != 30:
        raise RuntimeError(
            f"Regression suite must contain exactly 30 cases. "
            f"Found {len(REGRESSION_CASES)}."
        )

    return REGRESSION_CASES.copy()