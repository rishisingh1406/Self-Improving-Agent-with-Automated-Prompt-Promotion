from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import (
    Agent,
    PromptChangelog,
    PromptVersion,
)
from app.evaluation.models import EvaluationSummary
from app.promotion.decision import evaluate_promotion
from app.promotion.models import (
    PromotionDecision,
    PromotionPolicy,
)


class PromptRegistry:
    """Repository for versioned prompt management."""

    def __init__(self, db: Session):
        self.db = db

    # ---------------------------------------------------------
    # AGENTS
    # ---------------------------------------------------------

    def create_agent(
        self,
        name: str,
        description: str | None = None,
    ) -> Agent:
        agent = Agent(
            name=name,
            description=description,
        )

        self.db.add(agent)
        self.db.commit()
        self.db.refresh(agent)

        return agent

    def get_agent(
        self,
        name: str,
    ) -> Agent | None:
        statement = select(Agent).where(
            Agent.name == name
        )

        return self.db.scalar(statement)

    # ---------------------------------------------------------
    # PROMPT VERSIONS
    # ---------------------------------------------------------

    def create_prompt_version(
        self,
        agent_id,
        prompt_text: str,
        change_reason: str | None = None,
        parent_version: int | None = None,
        overall_score: float | None = None,
        faithfulness_score: float | None = None,
        relevancy_score: float | None = None,
        correctness_score: float | None = None,
    ) -> PromptVersion:

        statement = (
            select(PromptVersion.version)
            .where(
                PromptVersion.agent_id == agent_id
            )
            .order_by(
                PromptVersion.version.desc()
            )
        )

        latest_version = self.db.scalar(statement)

        next_version = (
            latest_version + 1
            if latest_version is not None
            else 1
        )

        prompt = PromptVersion(
            agent_id=agent_id,
            version=next_version,
            prompt_text=prompt_text,
            active=False,
            parent_version=parent_version,
            change_reason=change_reason,
            overall_score=overall_score,
            faithfulness_score=faithfulness_score,
            relevancy_score=relevancy_score,
            correctness_score=correctness_score,
        )

        self.db.add(prompt)
        self.db.commit()
        self.db.refresh(prompt)

        return prompt

    def get_prompt(
        self,
        agent_id,
        version: int,
    ) -> PromptVersion | None:

        statement = select(PromptVersion).where(
            PromptVersion.agent_id == agent_id,
            PromptVersion.version == version,
        )

        return self.db.scalar(statement)

    def get_active_prompt(
        self,
        agent_id,
    ) -> PromptVersion | None:

        statement = select(PromptVersion).where(
            PromptVersion.agent_id == agent_id,
            PromptVersion.active.is_(True),
        )

        return self.db.scalar(statement)

    def list_versions(
        self,
        agent_id,
    ) -> list[PromptVersion]:

        statement = (
            select(PromptVersion)
            .where(
                PromptVersion.agent_id == agent_id
            )
            .order_by(
                PromptVersion.version.desc()
            )
        )

        return list(
            self.db.scalars(statement).all()
        )

    # ---------------------------------------------------------
    # PROMOTION DECISION
    # ---------------------------------------------------------

    def evaluate_candidate(
        self,
        agent_id,
        candidate_version: int,
        candidate_evaluation: EvaluationSummary,
        policy: PromotionPolicy | None = None,
    ) -> PromotionDecision:
        """
        Compare a candidate prompt against the currently
        active prompt.

        This method ONLY evaluates the promotion decision.
        It does not activate the prompt.

        Returns:
            PromotionDecision containing:
            - promote/reject decision
            - baseline score
            - candidate score
            - improvement margin
            - detected regressions
            - explanation
        """

        baseline_prompt = self.get_active_prompt(
            agent_id
        )

        if baseline_prompt is None:
            raise ValueError(
                "Cannot evaluate candidate promotion "
                "because no active baseline prompt exists."
            )

        candidate_prompt = self.get_prompt(
            agent_id,
            candidate_version,
        )

        if candidate_prompt is None:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "does not exist."
            )

        if candidate_prompt.active:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "is already active."
            )

        if policy is None:
            policy = PromotionPolicy()

        if (
            baseline_prompt.overall_score is None
            or baseline_prompt.faithfulness_score is None
            or baseline_prompt.relevancy_score is None
            or baseline_prompt.correctness_score is None
        ):
            raise ValueError(
                "Active baseline prompt does not have "
                "complete evaluation scores."
            )

        baseline_evaluation = EvaluationSummary(
            total_cases=0,
            passed_cases=0,
            failed_cases=0,
            overall_score=baseline_prompt.overall_score,
            faithfulness_score=(
                baseline_prompt.faithfulness_score
            ),
            relevancy_score=(
                baseline_prompt.relevancy_score
            ),
            correctness_score=(
                baseline_prompt.correctness_score
            ),
        )

        return evaluate_promotion(
            baseline=baseline_evaluation,
            candidate=candidate_evaluation,
            policy=policy,
        )

    # ---------------------------------------------------------
    # PROMOTION
    # ---------------------------------------------------------

    def promote_prompt(
        self,
        agent_id,
        version: int,
        reason: str,
        approved_by: str | None = None,
    ) -> PromptVersion:

        prompt = self.get_prompt(
            agent_id,
            version,
        )

        if prompt is None:
            raise ValueError(
                f"Prompt version {version} does not exist."
            )

        current = self.get_active_prompt(
            agent_id
        )

        from_version = (
            current.version
            if current is not None
            else None
        )

        before_score = (
            current.overall_score
            if current is not None
            else None
        )

        # Deactivate current production prompt.
        self.db.execute(
            update(PromptVersion)
            .where(
                PromptVersion.agent_id == agent_id
            )
            .values(active=False)
        )

        # Activate new prompt.
        prompt.active = True
        prompt.promoted_at = datetime.utcnow()

        after_score = prompt.overall_score

        improvement_margin = None

        if (
            before_score is not None
            and after_score is not None
        ):
            improvement_margin = (
                after_score - before_score
            )

        changelog = PromptChangelog(
            agent_id=agent_id,
            from_version=from_version,
            to_version=version,
            action="promotion",
            reason=reason,
            before_score=before_score,
            after_score=after_score,
            improvement_margin=improvement_margin,
            approved_by=approved_by,
        )

        self.db.add(changelog)
        self.db.commit()
        self.db.refresh(prompt)

        return prompt

    # ---------------------------------------------------------
    # PROMOTE IF APPROVED
    # ---------------------------------------------------------

    def promote_if_approved(
        self,
        agent_id,
        candidate_version: int,
        candidate_evaluation: EvaluationSummary,
        policy: PromotionPolicy | None = None,
        approved_by: str | None = None,
    ) -> tuple[PromotionDecision, PromptVersion | None]:
        """
        Evaluate a candidate and promote it only when it
        satisfies the Day 88 promotion policy.

        Returns:

            (
                PromotionDecision,
                promoted_prompt_or_none,
            )

        A rejected candidate is never activated.
        """

        decision = self.evaluate_candidate(
            agent_id=agent_id,
            candidate_version=candidate_version,
            candidate_evaluation=candidate_evaluation,
            policy=policy,
        )

        if not decision.promote:
            return decision, None

        promoted_prompt = self.promote_prompt(
            agent_id=agent_id,
            version=candidate_version,
            reason=decision.reason,
            approved_by=approved_by,
        )

        return decision, promoted_prompt

    # ---------------------------------------------------------
    # ROLLBACK
    # ---------------------------------------------------------

    def rollback(
        self,
        agent_id,
        version: int,
        reason: str,
        approved_by: str | None = None,
    ) -> PromptVersion:

        prompt = self.get_prompt(
            agent_id,
            version,
        )

        if prompt is None:
            raise ValueError(
                f"Prompt version {version} does not exist."
            )

        current = self.get_active_prompt(
            agent_id
        )

        from_version = (
            current.version
            if current is not None
            else None
        )

        before_score = (
            current.overall_score
            if current is not None
            else None
        )

        self.db.execute(
            update(PromptVersion)
            .where(
                PromptVersion.agent_id == agent_id
            )
            .values(active=False)
        )

        prompt.active = True
        prompt.promoted_at = datetime.utcnow()

        changelog = PromptChangelog(
            agent_id=agent_id,
            from_version=from_version,
            to_version=version,
            action="rollback",
            reason=reason,
            before_score=before_score,
            after_score=prompt.overall_score,
            approved_by=approved_by,
        )

        self.db.add(changelog)
        self.db.commit()
        self.db.refresh(prompt)

        return prompt

    # ---------------------------------------------------------
    # CHANGELOG
    # ---------------------------------------------------------

    def get_changelog(
        self,
        agent_id,
    ) -> list[PromptChangelog]:

        statement = (
            select(PromptChangelog)
            .where(
                PromptChangelog.agent_id == agent_id
            )
            .order_by(
                PromptChangelog.created_at.desc()
            )
        )

        return list(
            self.db.scalars(statement).all()
        )