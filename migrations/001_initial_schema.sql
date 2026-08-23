-- ============================================================
-- Project 8: Self-Improving Agent
-- Prompt Registry Initial Schema
-- Day 85
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";


-- ============================================================
-- AGENTS
-- ============================================================

CREATE TABLE IF NOT EXISTS agents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    name VARCHAR(100) NOT NULL UNIQUE,

    description TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- PROMPT VERSIONS
-- ============================================================

CREATE TABLE IF NOT EXISTS prompt_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    agent_id UUID NOT NULL
        REFERENCES agents(id)
        ON DELETE CASCADE,

    version INTEGER NOT NULL,

    prompt_text TEXT NOT NULL,

    -- Only one version for an agent should be active.
    active BOOLEAN NOT NULL DEFAULT FALSE,

    -- Evaluation scores
    overall_score DOUBLE PRECISION,
    faithfulness_score DOUBLE PRECISION,
    relevancy_score DOUBLE PRECISION,
    correctness_score DOUBLE PRECISION,

    -- Relationship to the previous prompt
    parent_version INTEGER,

    -- Why this version was created
    change_reason TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    promoted_at TIMESTAMPTZ,

    UNIQUE(agent_id, version)
);


-- ============================================================
-- PROMPT CHANGELOG
-- ============================================================

CREATE TABLE IF NOT EXISTS prompt_changelog (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    agent_id UUID NOT NULL
        REFERENCES agents(id)
        ON DELETE CASCADE,

    from_version INTEGER,

    to_version INTEGER NOT NULL,

    action VARCHAR(50) NOT NULL,

    reason TEXT,

    before_score DOUBLE PRECISION,

    after_score DOUBLE PRECISION,

    improvement_margin DOUBLE PRECISION,

    approved_by VARCHAR(255),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_prompt_versions_agent
    ON prompt_versions(agent_id);

CREATE INDEX IF NOT EXISTS idx_prompt_versions_active
    ON prompt_versions(agent_id, active);

CREATE INDEX IF NOT EXISTS idx_prompt_versions_created
    ON prompt_versions(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_prompt_changelog_agent
    ON prompt_changelog(agent_id);

CREATE INDEX IF NOT EXISTS idx_prompt_changelog_created
    ON prompt_changelog(created_at DESC);


-- ============================================================
-- SAFETY: ONLY ONE ACTIVE PROMPT PER AGENT
-- ============================================================

CREATE UNIQUE INDEX IF NOT EXISTS one_active_prompt_per_agent
    ON prompt_versions(agent_id)
    WHERE active = TRUE;