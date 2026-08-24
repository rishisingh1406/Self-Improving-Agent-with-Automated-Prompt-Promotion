CREATE TABLE IF NOT EXISTS tournaments (
    id SERIAL PRIMARY KEY,

    baseline_version INTEGER NOT NULL,
    candidate_version INTEGER NOT NULL,

    total_cases INTEGER NOT NULL,

    baseline_score DOUBLE PRECISION NOT NULL,
    candidate_score DOUBLE PRECISION NOT NULL,

    baseline_faithfulness_score DOUBLE PRECISION NOT NULL,
    candidate_faithfulness_score DOUBLE PRECISION NOT NULL,

    baseline_relevancy_score DOUBLE PRECISION NOT NULL,
    candidate_relevancy_score DOUBLE PRECISION NOT NULL,

    baseline_correctness_score DOUBLE PRECISION NOT NULL,
    candidate_correctness_score DOUBLE PRECISION NOT NULL,

    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS tournament_case_results (
    id SERIAL PRIMARY KEY,

    tournament_id INTEGER NOT NULL
        REFERENCES tournaments(id)
        ON DELETE CASCADE,

    prompt_version INTEGER NOT NULL,

    case_id VARCHAR(100) NOT NULL,

    passed BOOLEAN NOT NULL,

    score DOUBLE PRECISION NOT NULL,

    faithfulness_score DOUBLE PRECISION NOT NULL,
    relevancy_score DOUBLE PRECISION NOT NULL,
    correctness_score DOUBLE PRECISION NOT NULL,

    actual_answer TEXT,
    expected_answer TEXT,
    failure_reason TEXT,

    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


CREATE INDEX IF NOT EXISTS idx_tournaments_created_at
ON tournaments(created_at);


CREATE INDEX IF NOT EXISTS idx_tournament_case_results_tournament
ON tournament_case_results(tournament_id);