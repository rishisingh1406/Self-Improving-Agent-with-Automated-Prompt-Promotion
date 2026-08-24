from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class ApprovalStatus(str, Enum):
    """Possible states of a human promotion decision."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class ApprovalRequest:
    """
    Represents a candidate waiting for human review.
    """

    agent_id: str
    candidate_version: int
    requested_at: datetime
    status: ApprovalStatus = ApprovalStatus.PENDING
    approved_by: str | None = None
    reason: str | None = None
    decided_at: datetime | None = None


class HumanApprovalGate:
    """
    Human-in-the-loop gate for prompt promotion.

    Evaluation decides whether a candidate is eligible.

    This gate decides whether a human has approved it.

    A candidate must NOT become production without approval.
    """

    def __init__(self):
        self._requests: dict[
            tuple[str, int],
            ApprovalRequest,
        ] = {}

    # ========================================================
    # REQUEST APPROVAL
    # ========================================================

    def request_approval(
        self,
        agent_id: str,
        candidate_version: int,
        reason: str | None = None,
    ) -> ApprovalRequest:

        key = (
            str(agent_id),
            candidate_version,
        )

        existing = self._requests.get(key)

        if existing is not None:
            raise ValueError(
                f"Approval request already exists for "
                f"agent={agent_id}, "
                f"version={candidate_version}."
            )

        request = ApprovalRequest(
            agent_id=str(agent_id),
            candidate_version=candidate_version,
            requested_at=datetime.utcnow(),
            status=ApprovalStatus.PENDING,
            reason=reason,
        )

        self._requests[key] = request

        return request

    # ========================================================
    # GET REQUEST
    # ========================================================

    def get_request(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> ApprovalRequest | None:

        return self._requests.get(
            (
                str(agent_id),
                candidate_version,
            )
        )

    # ========================================================
    # APPROVE
    # ========================================================

    def approve(
        self,
        agent_id: str,
        candidate_version: int,
        approved_by: str,
        reason: str | None = None,
    ) -> ApprovalRequest:

        if not approved_by.strip():
            raise ValueError(
                "approved_by is required."
            )

        request = self.get_request(
            agent_id,
            candidate_version,
        )

        if request is None:
            raise ValueError(
                "No approval request exists for "
                f"agent={agent_id}, "
                f"version={candidate_version}."
            )

        if request.status != ApprovalStatus.PENDING:
            raise ValueError(
                "Approval request has already been "
                f"decided: {request.status.value}."
            )

        request.status = ApprovalStatus.APPROVED
        request.approved_by = approved_by
        request.reason = reason or request.reason
        request.decided_at = datetime.utcnow()

        return request

    # ========================================================
    # REJECT
    # ========================================================

    def reject(
        self,
        agent_id: str,
        candidate_version: int,
        rejected_by: str,
        reason: str,
    ) -> ApprovalRequest:

        if not rejected_by.strip():
            raise ValueError(
                "rejected_by is required."
            )

        if not reason.strip():
            raise ValueError(
                "A rejection reason is required."
            )

        request = self.get_request(
            agent_id,
            candidate_version,
        )

        if request is None:
            raise ValueError(
                "No approval request exists for "
                f"agent={agent_id}, "
                f"version={candidate_version}."
            )

        if request.status != ApprovalStatus.PENDING:
            raise ValueError(
                "Approval request has already been "
                f"decided: {request.status.value}."
            )

        request.status = ApprovalStatus.REJECTED
        request.approved_by = rejected_by
        request.reason = reason
        request.decided_at = datetime.utcnow()

        return request

    # ========================================================
    # PROMOTION CHECK
    # ========================================================

    def can_promote(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> bool:

        request = self.get_request(
            agent_id,
            candidate_version,
        )

        if request is None:
            return False

        return request.status == ApprovalStatus.APPROVED

    # ========================================================
    # REQUIRE APPROVAL
    # ========================================================

    def require_approval(
        self,
        agent_id: str,
        candidate_version: int,
    ) -> ApprovalRequest:

        request = self.get_request(
            agent_id,
            candidate_version,
        )

        if request is None:
            raise PermissionError(
                "Promotion blocked: "
                "no human approval request exists."
            )

        if request.status != ApprovalStatus.APPROVED:
            raise PermissionError(
                "Promotion blocked: "
                f"human approval status is "
                f"'{request.status.value}'."
            )

        return request