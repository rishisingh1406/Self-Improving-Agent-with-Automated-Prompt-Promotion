from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class PromotionState(str, Enum):
    """
    Lifecycle states for a candidate prompt.
    """

    CREATED = "created"
    EVALUATED = "evaluated"
    ELIGIBLE = "eligible"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    PROMOTED = "promoted"


@dataclass
class PromotionStateRecord:
    """
    Tracks the lifecycle of one candidate prompt.
    """

    agent_id: str
    candidate_version: int

    state: PromotionState = PromotionState.CREATED

    reason: str | None = None

    created_at: datetime | None = None
    updated_at: datetime | None = None


class PromotionStateMachine:
    """
    Controls valid state transitions for prompt promotion.

    The important invariant is:

        PENDING_APPROVAL
                |
          APPROVED
                |
            PROMOTED

    A candidate cannot jump directly from evaluation
    to production.
    """

    _ALLOWED_TRANSITIONS = {
        PromotionState.CREATED: {
            PromotionState.EVALUATED,
        },
        PromotionState.EVALUATED: {
            PromotionState.ELIGIBLE,
            PromotionState.REJECTED,
        },
        PromotionState.ELIGIBLE: {
            PromotionState.PENDING_APPROVAL,
            PromotionState.REJECTED,
        },
        PromotionState.PENDING_APPROVAL: {
            PromotionState.APPROVED,
            PromotionState.REJECTED,
        },
        PromotionState.APPROVED: {
            PromotionState.PROMOTED,
        },
        PromotionState.REJECTED: set(),
        PromotionState.PROMOTED: set(),
    }

    def __init__(self):
        self._records: dict[
            tuple[str, int],
            PromotionStateRecord,
        ] = {}

    # ========================================================
    # CREATE
    # ========================================================

    def create(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> PromotionStateRecord:

        key = (
            str(agent_id),
            candidate_version,
        )

        if key in self._records:
            raise ValueError(
                "State already exists for "
                f"agent={agent_id}, "
                f"version={candidate_version}."
            )

        now = datetime.utcnow()

        record = PromotionStateRecord(
            agent_id=str(agent_id),
            candidate_version=candidate_version,
            state=PromotionState.CREATED,
            created_at=now,
            updated_at=now,
        )

        self._records[key] = record

        return record

    # ========================================================
    # GET
    # ========================================================

    def get(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> PromotionStateRecord | None:

        return self._records.get(
            (
                str(agent_id),
                candidate_version,
            )
        )

    # ========================================================
    # TRANSITION
    # ========================================================

    def transition(
        self,
        agent_id: str,
        candidate_version: int,
        new_state: PromotionState,
        reason: str | None = None,
    ) -> PromotionStateRecord:

        record = self.get(
            agent_id,
            candidate_version,
        )

        if record is None:
            raise ValueError(
                "No state exists for "
                f"agent={agent_id}, "
                f"version={candidate_version}."
            )

        current_state = record.state

        allowed = self._ALLOWED_TRANSITIONS.get(
            current_state,
            set(),
        )

        if new_state not in allowed:
            raise ValueError(
                "Invalid promotion state transition: "
                f"{current_state.value} -> "
                f"{new_state.value}."
            )

        record.state = new_state
        record.reason = reason
        record.updated_at = datetime.utcnow()

        return record

    # ========================================================
    # EVALUATION
    # ========================================================

    def mark_evaluated(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> PromotionStateRecord:

        return self.transition(
            agent_id,
            candidate_version,
            PromotionState.EVALUATED,
        )

    # ========================================================
    # ELIGIBLE
    # ========================================================

    def mark_eligible(
        self,
        agent_id: str,
        candidate_version: int,
        reason: str | None = None,
    ) -> PromotionStateRecord:

        return self.transition(
            agent_id,
            candidate_version,
            PromotionState.ELIGIBLE,
            reason=reason,
        )

    # ========================================================
    # REQUEST HUMAN APPROVAL
    # ========================================================

    def request_approval(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> PromotionStateRecord:

        return self.transition(
            agent_id,
            candidate_version,
            PromotionState.PENDING_APPROVAL,
        )

    # ========================================================
    # HUMAN APPROVAL
    # ========================================================

    def approve(
        self,
        agent_id: str,
        candidate_version: int,
        reason: str | None = None,
    ) -> PromotionStateRecord:

        return self.transition(
            agent_id,
            candidate_version,
            PromotionState.APPROVED,
            reason=reason,
        )

    # ========================================================
    # HUMAN REJECTION
    # ========================================================

    def reject(
        self,
        agent_id: str,
        candidate_version: int,
        reason: str,
    ) -> PromotionStateRecord:

        if not reason.strip():
            raise ValueError(
                "A rejection reason is required."
            )

        return self.transition(
            agent_id,
            candidate_version,
            PromotionState.REJECTED,
            reason=reason,
        )

    # ========================================================
    # PROMOTE
    # ========================================================

    def mark_promoted(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> PromotionStateRecord:

        record = self.get(
            agent_id,
            candidate_version,
        )

        if record is None:
            raise ValueError(
                "No state exists for "
                f"agent={agent_id}, "
                f"version={candidate_version}."
            )

        if record.state != PromotionState.APPROVED:
            raise PermissionError(
                "Promotion blocked: candidate must "
                "be explicitly approved by a human."
            )

        return self.transition(
            agent_id,
            candidate_version,
            PromotionState.PROMOTED,
        )

    # ========================================================
    # PROMOTION CHECK
    # ========================================================

    def can_promote(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> bool:

        record = self.get(
            agent_id,
            candidate_version,
        )

        if record is None:
            return False

        return record.state == PromotionState.APPROVED