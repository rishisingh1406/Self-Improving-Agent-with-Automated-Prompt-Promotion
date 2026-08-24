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
    """
    Repository for versioned prompt management.

    Responsibilities:

    - Agent management
    - Prompt version management
    - Day 88 promotion evaluation
    - Day 89 human approval workflow
    - Production promotion
    - Rollback
    - Promotion changelog
    """

    def __init__(self, db: Session):
        self.db = db

    # =========================================================
    # AGENTS
    # =========================================================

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

    # =========================================================
    # PROMPT VERSIONS
    # =========================================================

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

            # Day 89 HITL state
            approval_status="none",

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

    # =========================================================
    # DAY 88 — PROMOTION DECISION
    # =========================================================

    def evaluate_candidate(
        self,
        agent_id,
        candidate_version: int,
        candidate_evaluation: EvaluationSummary,
        policy: PromotionPolicy | None = None,
    ) -> PromotionDecision:
        """
        Compare a candidate against the active baseline.

        This method ONLY evaluates the candidate.

        It does NOT:

        - request human approval
        - activate the prompt
        - modify production

        Day 88 rules are enforced by evaluate_promotion().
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

        # -----------------------------------------------------
        # Baseline must have complete evaluation data.
        # -----------------------------------------------------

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

    # =========================================================
    # DAY 89 — REQUEST HUMAN APPROVAL
    # =========================================================

    def request_approval(
        self,
        agent_id,
        candidate_version: int,
        decision: PromotionDecision,
    ) -> PromptVersion:
        """
        Put a Day-88-approved candidate into the HITL queue.

        The prompt remains inactive.

        State transition:

            none
              ↓
            pending

        Production is NOT modified.
        """

        if not decision.promote:
            raise ValueError(
                "Cannot request human approval for a "
                "candidate that failed the promotion policy."
            )

        prompt = self.get_prompt(
            agent_id,
            candidate_version,
        )

        if prompt is None:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "does not exist."
            )

        if prompt.active:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "is already active."
            )

        if prompt.approval_status == "pending":
            raise ValueError(
                f"Prompt version {candidate_version} "
                "already has a pending approval request."
            )

        if prompt.approval_status == "approved":
            raise ValueError(
                f"Prompt version {candidate_version} "
                "has already been approved."
            )

        now = datetime.utcnow()

        prompt.approval_status = "pending"
        prompt.approval_reason = decision.reason
        prompt.approval_requested_at = now
        prompt.approval_decided_at = None
        prompt.approved_by = None

        changelog = PromptChangelog(
            agent_id=agent_id,
            from_version=prompt.parent_version,
            to_version=candidate_version,
            action="approval_requested",
            reason=decision.reason,
            before_score=decision.baseline_score,
            after_score=decision.candidate_score,
            improvement_margin=decision.improvement_margin,
            approved_by=None,
        )

        self.db.add(changelog)
        self.db.commit()
        self.db.refresh(prompt)

        return prompt

    # =========================================================
    # DAY 89 — HUMAN APPROVAL
    # =========================================================

    def approve_prompt(
        self,
        agent_id,
        candidate_version: int,
        approved_by: str,
        reason: str | None = None,
    ) -> PromptVersion:
        """
        Record explicit human approval.

        IMPORTANT:

        Approval is recorded first.

        Only after the database confirms the candidate is
        approved does this method call promote_prompt().

        This guarantees that promote_prompt() itself remains
        protected by the approval gate.
        """

        if not approved_by or not approved_by.strip():
            raise ValueError(
                "approved_by is required for human approval."
            )

        prompt = self.get_prompt(
            agent_id,
            candidate_version,
        )

        if prompt is None:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "does not exist."
            )

        if prompt.active:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "is already active."
            )

        if prompt.approval_status != "pending":
            raise ValueError(
                f"Prompt version {candidate_version} "
                f"cannot be approved because its approval "
                f"status is '{prompt.approval_status}'. "
                "Only pending promotions can be approved."
            )

        now = datetime.utcnow()

        prompt.approval_status = "approved"
        prompt.approved_by = approved_by

        prompt.approval_reason = (
            reason
            if reason is not None
            else prompt.approval_reason
        )

        prompt.approval_decided_at = now

        # -----------------------------------------------------
        # Record approval before promotion.
        # -----------------------------------------------------

        approval_changelog = PromptChangelog(
            agent_id=agent_id,
            from_version=prompt.parent_version,
            to_version=candidate_version,
            action="approval_granted",
            reason=(
                reason
                if reason is not None
                else "Human approval granted."
            ),
            before_score=None,
            after_score=prompt.overall_score,
            improvement_margin=None,
            approved_by=approved_by,
        )

        self.db.add(approval_changelog)

        self.db.commit()
        self.db.refresh(prompt)

        # -----------------------------------------------------
        # Only now is production promotion allowed.
        # -----------------------------------------------------

        return self.promote_prompt(
            agent_id=agent_id,
            version=candidate_version,
            reason=(
                reason
                if reason is not None
                else "Human approval granted."
            ),
            approved_by=approved_by,
        )

    # =========================================================
    # DAY 89 — HUMAN REJECTION
    # =========================================================

    def reject_prompt(
        self,
        agent_id,
        candidate_version: int,
        rejected_by: str,
        reason: str,
    ) -> PromptVersion:
        """
        Reject a pending promotion.

        Rejected prompts remain inactive.
        """

        if not rejected_by or not rejected_by.strip():
            raise ValueError(
                "rejected_by is required for rejection."
            )

        if not reason or not reason.strip():
            raise ValueError(
                "A rejection reason is required."
            )

        prompt = self.get_prompt(
            agent_id,
            candidate_version,
        )

        if prompt is None:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "does not exist."
            )

        if prompt.active:
            raise ValueError(
                f"Prompt version {candidate_version} "
                "is already active."
            )

        if prompt.approval_status != "pending":
            raise ValueError(
                f"Prompt version {candidate_version} "
                f"cannot be rejected because its approval "
                f"status is '{prompt.approval_status}'. "
                "Only pending promotions can be rejected."
            )

        now = datetime.utcnow()

        prompt.approval_status = "rejected"
        prompt.approved_by = rejected_by
        prompt.approval_reason = reason
        prompt.approval_decided_at = now
        prompt.active = False

        changelog = PromptChangelog(
            agent_id=agent_id,
            from_version=prompt.parent_version,
            to_version=candidate_version,
            action="approval_rejected",
            reason=reason,
            before_score=None,
            after_score=prompt.overall_score,
            improvement_margin=None,
            approved_by=rejected_by,
        )

        self.db.add(changelog)

        self.db.commit()
        self.db.refresh(prompt)

        return prompt

    # =========================================================
    # DAY 89 — PROMOTION GATE
    # =========================================================

    def promote_prompt(
        self,
        agent_id,
        version: int,
        reason: str,
        approved_by: str | None = None,
    ) -> PromptVersion:
        """
        Activate a prompt in production.

        HARD SAFETY RULE:

        A prompt can NEVER be promoted unless:

            approval_status == "approved"

        This protects production even if another piece of
        application code accidentally calls promote_prompt()
        directly.
        """

        prompt = self.get_prompt(
            agent_id,
            version,
        )

        if prompt is None:
            raise ValueError(
                f"Prompt version {version} does not exist."
            )

        # -----------------------------------------------------
        # HARD HUMAN APPROVAL GATE
        # -----------------------------------------------------

        if not prompt.active:

            if prompt.approval_status != "approved":
                raise PermissionError(
                    f"Prompt version {version} cannot be "
                    "promoted because explicit human approval "
                    "has not been granted."
                )

            if not prompt.approved_by:
                raise PermissionError(
                    f"Prompt version {version} is marked "
                    "approved but has no approver."
                )

        # -----------------------------------------------------
        # Current production baseline
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # Deactivate current production prompt.
        # -----------------------------------------------------

        self.db.execute(
            update(PromptVersion)
            .where(
                PromptVersion.agent_id == agent_id
            )
            .values(active=False)
        )

        # -----------------------------------------------------
        # Activate approved prompt.
        # -----------------------------------------------------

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
            approved_by=(
                approved_by
                if approved_by is not None
                else prompt.approved_by
            ),
        )

        self.db.add(changelog)

        self.db.commit()
        self.db.refresh(prompt)

        return prompt

    # =========================================================
    # DAY 89 — EVALUATE + REQUEST APPROVAL
    # =========================================================

    def promote_if_approved(
        self,
        agent_id,
        candidate_version: int,
        candidate_evaluation: EvaluationSummary,
        policy: PromotionPolicy | None = None,
    ) -> tuple[
        PromotionDecision,
        PromptVersion | None,
    ]:
        """
        Day 89 HITL entry point.

        Despite the historical method name
        'promote_if_approved', this method DOES NOT promote.

        It:

        1. Evaluates candidate using Day 88 policy.
        2. Rejects candidates that fail.
        3. Creates a human approval request for candidates
           that pass.
        4. Leaves the candidate inactive.

        Human approval must subsequently call:

            approve_prompt()

        or:

            reject_prompt()
        """

        decision = self.evaluate_candidate(
            agent_id=agent_id,
            candidate_version=candidate_version,
            candidate_evaluation=candidate_evaluation,
            policy=policy,
        )

        # -----------------------------------------------------
        # Day 88 policy failed.
        # -----------------------------------------------------

        if not decision.promote:
            return decision, None

        # -----------------------------------------------------
        # Day 88 policy passed.
        #
        # Day 89 now requires human approval.
        # -----------------------------------------------------

        pending_prompt = self.request_approval(
            agent_id=agent_id,
            candidate_version=candidate_version,
            decision=decision,
        )

        return decision, pending_prompt

    # =========================================================
    # ROLLBACK
    # =========================================================

    def rollback(
        self,
        agent_id,
        version: int,
        reason: str,
        approved_by: str | None = None,
    ) -> PromptVersion:
        """
        Roll back to a previous prompt version.

        Rollback is intentionally separate from normal
        candidate promotion.

        This is an operational recovery mechanism rather than
        an automatic improvement promotion.
        """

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

    # =========================================================
    # CHANGELOG
    # =========================================================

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