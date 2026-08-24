import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
    )

    prompt_versions = relationship(
        "PromptVersion",
        back_populates="agent",
        cascade="all, delete-orphan",
    )


class PromptVersion(Base):
    __tablename__ = "prompt_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    prompt_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # ---------------------------------------------------------
    # PRODUCTION STATE
    # ---------------------------------------------------------

    active: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # ---------------------------------------------------------
    # EVALUATION SCORES
    # ---------------------------------------------------------

    overall_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    faithfulness_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    relevancy_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    correctness_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # ---------------------------------------------------------
    # VERSION LINEAGE
    # ---------------------------------------------------------

    parent_version: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    change_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # ---------------------------------------------------------
    # CREATION / PROMOTION
    # ---------------------------------------------------------

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
    )

    promoted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ---------------------------------------------------------
    # HUMAN APPROVAL / HITL
    # ---------------------------------------------------------

    approval_status: Mapped[str] = mapped_column(
        String(30),
        default="none",
        nullable=False,
    )

    approval_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    approved_by: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    approval_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    approval_decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    agent = relationship(
        "Agent",
        back_populates="prompt_versions",
    )

    __table_args__ = (
        UniqueConstraint(
            "agent_id",
            "version",
            name="uq_agent_prompt_version",
        ),
        Index(
            "idx_prompt_versions_agent",
            "agent_id",
        ),
        Index(
            "idx_prompt_versions_approval_status",
            "approval_status",
        ),
    )


class PromptChangelog(Base):
    __tablename__ = "prompt_changelog"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
    )

    from_version: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    to_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    before_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    after_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    improvement_margin: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    approved_by: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
    )