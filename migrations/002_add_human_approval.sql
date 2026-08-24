-- ============================================================
-- Project 8: Self-Improving Agent
-- Human Approval / HITL Gate
-- Day 89
-- ============================================================

-- ============================================================
-- PROMPT VERSIONS: HUMAN APPROVAL STATE
-- ============================================================

ALTER TABLE prompt_versions
ADD COLUMN IF NOT EXISTS approval_status VARCHAR(30)
    NOT NULL DEFAULT 'none';

ALTER TABLE prompt_versions
ADD COLUMN IF NOT EXISTS approval_reason TEXT;

ALTER TABLE prompt_versions
ADD COLUMN IF NOT EXISTS approved_by VARCHAR(255);

ALTER TABLE prompt_versions
ADD COLUMN IF NOT EXISTS approval_requested_at TIMESTAMPTZ;

ALTER TABLE prompt_versions
ADD COLUMN IF NOT EXISTS approval_decided_at TIMESTAMPTZ;


-- ============================================================
-- APPROVAL STATUS INDEX
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_prompt_versions_approval_status
    ON prompt_versions(approval_status);


-- ============================================================
-- SAFETY CHECK
-- ============================================================

ALTER TABLE prompt_versions
ADD CONSTRAINT chk_prompt_versions_approval_status
CHECK (
    approval_status IN (
        'none',
        'pending',
        'approved',
        'rejected'
    )
);