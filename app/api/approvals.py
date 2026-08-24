from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.repositories import PromptRegistry


router = APIRouter(
    prefix="/approvals",
    tags=["Human Approval"],
)


# ============================================================
# REQUEST MODELS
# ============================================================


class ApprovalDecisionRequest(BaseModel):
    approved_by: str
    reason: str | None = None


class RejectionRequest(BaseModel):
    rejected_by: str
    reason: str


# ============================================================
# GET PENDING APPROVAL
# ============================================================


@router.get(
    "/{agent_id}/{version}",
)
def get_approval(
    agent_id: str,
    version: int,
    db: Session = Depends(get_db),
):
    """
    Get the current approval state of a prompt version.
    """

    registry = PromptRegistry(db)

    prompt = registry.get_prompt(
        agent_id=agent_id,
        version=version,
    )

    if prompt is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Prompt version {version} "
                "does not exist."
            ),
        )

    return {
        "agent_id": str(agent_id),
        "version": prompt.version,
        "approval_status": prompt.approval_status,
        "approval_reason": prompt.approval_reason,
        "approved_by": prompt.approved_by,
        "approval_requested_at": (
            prompt.approval_requested_at
        ),
        "approval_decided_at": (
            prompt.approval_decided_at
        ),
        "active": prompt.active,
    }


# ============================================================
# APPROVE PROMOTION
# ============================================================


@router.post(
    "/{agent_id}/{version}/approve",
)
def approve_promotion(
    agent_id: str,
    version: int,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
):
    """
    Human approval gate.

    A pending candidate becomes production only after
    this endpoint is explicitly called.
    """

    registry = PromptRegistry(db)

    try:
        prompt = registry.approve_prompt(
            agent_id=agent_id,
            candidate_version=version,
            approved_by=request.approved_by,
            reason=request.reason,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return {
        "status": "approved",
        "message": (
            f"Prompt version {version} "
            "has been approved and promoted."
        ),
        "agent_id": str(agent_id),
        "version": prompt.version,
        "approval_status": prompt.approval_status,
        "approved_by": prompt.approved_by,
        "active": prompt.active,
        "promoted_at": prompt.promoted_at,
    }


# ============================================================
# REJECT PROMOTION
# ============================================================


@router.post(
    "/{agent_id}/{version}/reject",
)
def reject_promotion(
    agent_id: str,
    version: int,
    request: RejectionRequest,
    db: Session = Depends(get_db),
):
    """
    Human rejection gate.

    A rejected candidate remains inactive.
    """

    registry = PromptRegistry(db)

    try:
        prompt = registry.reject_prompt(
            agent_id=agent_id,
            candidate_version=version,
            rejected_by=request.rejected_by,
            reason=request.reason,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return {
        "status": "rejected",
        "message": (
            f"Prompt version {version} "
            "has been rejected."
        ),
        "agent_id": str(agent_id),
        "version": prompt.version,
        "approval_status": prompt.approval_status,
        "approved_by": prompt.approved_by,
        "active": prompt.active,
        "reason": prompt.approval_reason,
    }