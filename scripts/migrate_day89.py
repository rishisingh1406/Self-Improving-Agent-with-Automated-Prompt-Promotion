from sqlalchemy import text

from app.db.database import engine


def migrate():
    statements = [
        """
        ALTER TABLE prompt_versions
        ADD COLUMN IF NOT EXISTS approval_status
        VARCHAR(20) NOT NULL DEFAULT 'none'
        """,
        """
        ALTER TABLE prompt_versions
        ADD COLUMN IF NOT EXISTS approval_reason
        TEXT
        """,
        """
        ALTER TABLE prompt_versions
        ADD COLUMN IF NOT EXISTS approved_by
        VARCHAR(255)
        """,
        """
        ALTER TABLE prompt_versions
        ADD COLUMN IF NOT EXISTS approval_requested_at
        TIMESTAMP
        """,
        """
        ALTER TABLE prompt_versions
        ADD COLUMN IF NOT EXISTS approval_decided_at
        TIMESTAMP
        """,
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    print("Day 89 database migration completed.")


if __name__ == "__main__":
    migrate()