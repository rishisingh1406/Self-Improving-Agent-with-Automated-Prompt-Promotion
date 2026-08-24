from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable


class HITLDecision(str, Enum):
    """
    Human decision for a pending prompt promotion.
    """

    APPROVE = "approve"
    REJECT = "reject"


@dataclass
class ApprovalRequest:
    """
    Represents a candidate waiting for human approval.
    """

    agent_id: Any
    candidate_version: int
    reason: str
    baseline_score: float | None = None
    candidate_score: float | None = None
    improvement_margin: float | None = None


@dataclass
class ApprovalResult:
    """
    Result returned after a human makes a decision.
    """

    decision: HITLDecision
    approved_by: str
    reason: str | None = None


class HITLGraph:
    """
    Human-in-the-loop approval workflow.

    Flow:

        Promotion Evaluation
                |
                v
        Candidate Eligible?
           /          \
         No            Yes
         |              |
       Reject      Request Approval
                        |
                        v
                  Human Decision
                    /       \
              Approve       Reject
                 |             |
                 v             v
             Promote        Keep Inactive
    """

    def __init__(
        self,
        request_approval: Callable[
            [ApprovalRequest],
            Any,
        ],
        approve_prompt: Callable[
            [Any, int, str, str | None],
            Any,
        ],
        reject_prompt: Callable[
            [Any, int, str, str],
            Any,
        ],
    ):
        self.request_approval = request_approval
        self.approve_prompt = approve_prompt
        self.reject_prompt = reject_prompt

    def create_request(
        self,
        agent_id: Any,
        candidate_version: int,
        reason: str,
        baseline_score: float | None = None,
        candidate_score: float | None = None,
        improvement_margin: float | None = None,
    ) -> ApprovalRequest:
        """
        Create an approval request for a promotion-eligible
        candidate.

        This does NOT promote the candidate.
        """

        if candidate_version <= 0:
            raise ValueError(
                "candidate_version must be greater than zero."
            )

        if not reason or not reason.strip():
            raise ValueError(
                "Approval request reason is required."
            )

        return ApprovalRequest(
            agent_id=agent_id,
            candidate_version=candidate_version,
            reason=reason,
            baseline_score=baseline_score,
            candidate_score=candidate_score,
            improvement_margin=improvement_margin,
        )

    def submit_request(
        self,
        request: ApprovalRequest,
    ) -> Any:
        """
        Send the candidate into the persistent approval queue.
        """

        return self.request_approval(request)

    def resolve(
        self,
        request: ApprovalRequest,
        decision: ApprovalResult,
    ) -> Any:
        """
        Resolve a pending human approval request.

        APPROVE:
            The repository's approve_prompt() method is called.

        REJECT:
            The repository's reject_prompt() method is called.

        No automatic promotion happens without APPROVE.
        """

        if not decision.approved_by.strip():
            raise ValueError(
                "A human identity is required to resolve "
                "an approval request."
            )

        if decision.decision == HITLDecision.APPROVE:
            return self.approve_prompt(
                request.agent_id,
                request.candidate_version,
                decision.approved_by,
                decision.reason,
            )

        if decision.decision == HITLDecision.REJECT:
            rejection_reason = (
                decision.reason
                or "Human reviewer rejected the promotion."
            )

            return self.reject_prompt(
                request.agent_id,
                request.candidate_version,
                decision.approved_by,
                rejection_reason,
            )

        raise ValueError(
            f"Unsupported HITL decision: {decision.decision}"
        )