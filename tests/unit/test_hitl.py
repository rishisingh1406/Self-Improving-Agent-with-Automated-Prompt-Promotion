import pytest

from app.hitl.state import (
    PromotionState,
    PromotionStateMachine,
)

from app.hitl.approval import (
    ApprovalStatus,
    HumanApprovalGate,
)


AGENT_ID = "test-agent"
CANDIDATE_VERSION = 2


# ============================================================
# STATE MACHINE
# ============================================================


def create_state_machine():
    machine = PromotionStateMachine()

    machine.create(
        agent_id=AGENT_ID,
        candidate_version=CANDIDATE_VERSION,
    )

    return machine


def move_to_approval(machine):
    machine.mark_evaluated(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    machine.mark_eligible(
        AGENT_ID,
        CANDIDATE_VERSION,
        reason="Candidate passed evaluation.",
    )

    machine.request_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )


def test_candidate_starts_created():
    machine = create_state_machine()

    record = machine.get(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert record is not None
    assert record.state == PromotionState.CREATED


def test_candidate_moves_to_evaluated():
    machine = create_state_machine()

    machine.mark_evaluated(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    record = machine.get(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert record.state == PromotionState.EVALUATED


def test_candidate_becomes_eligible():
    machine = create_state_machine()

    machine.mark_evaluated(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    machine.mark_eligible(
        AGENT_ID,
        CANDIDATE_VERSION,
        reason="Score improved.",
    )

    record = machine.get(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert record.state == PromotionState.ELIGIBLE
    assert record.reason == "Score improved."


def test_eligible_candidate_requires_human_approval():
    machine = create_state_machine()

    machine.mark_evaluated(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    machine.mark_eligible(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    # Candidate is evaluation-eligible, but has NOT
    # received human approval.
    #
    # Therefore production promotion MUST be blocked.
    with pytest.raises(PermissionError):
        machine.mark_promoted(
            AGENT_ID,
            CANDIDATE_VERSION,
        )


def test_candidate_enters_pending_approval():
    machine = create_state_machine()

    move_to_approval(machine)

    record = machine.get(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert (
        record.state
        == PromotionState.PENDING_APPROVAL
    )


def test_approval_allows_promotion():
    machine = create_state_machine()

    move_to_approval(machine)

    machine.approve(
        AGENT_ID,
        CANDIDATE_VERSION,
        reason="Reviewed and approved.",
    )

    record = machine.get(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert record.state == PromotionState.APPROVED

    machine.mark_promoted(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    record = machine.get(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert record.state == PromotionState.PROMOTED


def test_rejected_candidate_cannot_be_promoted():
    machine = create_state_machine()

    move_to_approval(machine)

    machine.reject(
        AGENT_ID,
        CANDIDATE_VERSION,
        reason="Candidate introduces undesirable behavior.",
    )

    record = machine.get(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert record.state == PromotionState.REJECTED

    with pytest.raises(PermissionError):
        machine.mark_promoted(
            AGENT_ID,
            CANDIDATE_VERSION,
        )


def test_invalid_transition_is_blocked():
    machine = create_state_machine()

    with pytest.raises(ValueError):
        machine.transition(
            AGENT_ID,
            CANDIDATE_VERSION,
            PromotionState.PROMOTED,
        )


# ============================================================
# HUMAN APPROVAL GATE
# ============================================================


def test_approval_request_starts_pending():
    gate = HumanApprovalGate()

    request = gate.request_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert request.status == ApprovalStatus.PENDING
    assert request.agent_id == AGENT_ID

    assert (
        request.candidate_version
        == CANDIDATE_VERSION
    )


def test_pending_request_cannot_promote():
    gate = HumanApprovalGate()

    gate.request_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert (
        gate.can_promote(
            AGENT_ID,
            CANDIDATE_VERSION,
        )
        is False
    )

    with pytest.raises(PermissionError):
        gate.require_approval(
            AGENT_ID,
            CANDIDATE_VERSION,
        )


def test_human_approval_allows_promotion():
    gate = HumanApprovalGate()

    gate.request_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    request = gate.approve(
        AGENT_ID,
        CANDIDATE_VERSION,
        approved_by="rishi",
        reason="Reviewed candidate.",
    )

    assert request.status == ApprovalStatus.APPROVED
    assert request.approved_by == "rishi"
    assert request.decided_at is not None

    assert (
        gate.can_promote(
            AGENT_ID,
            CANDIDATE_VERSION,
        )
        is True
    )

    approved_request = gate.require_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    assert (
        approved_request.status
        == ApprovalStatus.APPROVED
    )


def test_human_rejection_blocks_promotion():
    gate = HumanApprovalGate()

    gate.request_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    request = gate.reject(
        AGENT_ID,
        CANDIDATE_VERSION,
        rejected_by="rishi",
        reason="Not safe to promote.",
    )

    assert request.status == ApprovalStatus.REJECTED

    assert (
        gate.can_promote(
            AGENT_ID,
            CANDIDATE_VERSION,
        )
        is False
    )

    with pytest.raises(PermissionError):
        gate.require_approval(
            AGENT_ID,
            CANDIDATE_VERSION,
        )


def test_rejection_requires_reason():
    gate = HumanApprovalGate()

    gate.request_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    with pytest.raises(ValueError):
        gate.reject(
            AGENT_ID,
            CANDIDATE_VERSION,
            rejected_by="rishi",
            reason="",
        )


def test_decision_cannot_be_changed():
    gate = HumanApprovalGate()

    gate.request_approval(
        AGENT_ID,
        CANDIDATE_VERSION,
    )

    gate.approve(
        AGENT_ID,
        CANDIDATE_VERSION,
        approved_by="rishi",
    )

    with pytest.raises(ValueError):
        gate.reject(
            AGENT_ID,
            CANDIDATE_VERSION,
            rejected_by="rishi",
            reason="Changed my mind.",
        )