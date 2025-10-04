from __future__ import annotations

from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import get_current_user
from ..database import get_db
from ..models import (
    Approval,
    ApprovalRule,
    ApprovalRuleApprover,
    ApprovalStatus,
    ExpenseRequest,
    RequestStatus,
    User,
)

router = APIRouter(prefix="/requests", tags=["requests"])


@router.post("/", response_model=schemas.ExpenseRequestOut)
def submit_request(
    payload: schemas.ExpenseRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rule = db.get(ApprovalRule, payload.rule_id)
    if rule is None or rule.company_id != current_user.company_id:
        raise HTTPException(status_code=404, detail="Rule not found")

    req = ExpenseRequest(
        user_id=current_user.id,
        rule_id=rule.id,
        amount=payload.amount,
        currency=current_user.company.currency if hasattr(current_user, "company") and current_user.company else "USD",
        description=payload.description,
        status=RequestStatus.pending,
    )
    db.add(req)
    db.flush()

    # Build approval plan from rule
    approvers: List[ApprovalRuleApprover] = list(rule.approvers)

    # If manager required and user has manager, place as position 0 (before sequence)
    if rule.is_manager_required and current_user.manager_id:
        db.add(
            Approval(
                request_id=req.id,
                approver_id=current_user.manager_id,
                is_required=True,
                sequence_position=0,
            )
        )

    for a in approvers:
        db.add(
            Approval(
                request_id=req.id,
                approver_id=a.user_id,
                is_required=a.is_required,
                sequence_position=a.position,
            )
        )

    req.status = RequestStatus.in_review if (rule.is_manager_required or approvers) else RequestStatus.approved
    db.commit()
    db.refresh(req)
    return req


@router.get("/", response_model=list[schemas.ExpenseRequestOut])
def my_requests(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    stmt = select(ExpenseRequest).where(ExpenseRequest.user_id == current_user.id)
    return list(db.scalars(stmt).unique().all())


@router.get("/inbox", response_model=list[schemas.ExpenseRequestOut])
def requests_to_approve(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    stmt = (
        select(ExpenseRequest)
        .join(Approval)
        .where(
            Approval.approver_id == current_user.id,
            Approval.status == ApprovalStatus.pending,
        )
    )
    return list(db.scalars(stmt).unique().all())


@router.post("/{request_id}/decide", response_model=schemas.ExpenseRequestOut)
def decide(
    request_id: int,
    payload: schemas.ApprovalDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    req = db.get(ExpenseRequest, request_id)
    if req is None or req.user.company_id != current_user.company_id:
        raise HTTPException(status_code=404, detail="Request not found")

    # Find the pending approval for this user
    stmt = select(Approval).where(
        Approval.request_id == req.id,
        Approval.approver_id == current_user.id,
        Approval.status == ApprovalStatus.pending,
    )
    approval = db.scalar(stmt)
    if approval is None:
        raise HTTPException(status_code=400, detail="No pending approval for this user")

    # Apply decision
    approval.status = payload.decision
    approval.decided_at = datetime.utcnow()

    # Recompute request status
    approvals = req.approvals
    total = len([a for a in approvals])
    approved = len([a for a in approvals if a.status == ApprovalStatus.approved])
    rejected = len([a for a in approvals if a.status == ApprovalStatus.rejected])

    if rejected > 0:
        req.status = RequestStatus.rejected
    else:
        percent = int(approved * 100 / max(total, 1))
        if percent >= req.rule.minimum_approval_percent and all(
            not a.is_required or a.status == ApprovalStatus.approved for a in approvals
        ):
            req.status = RequestStatus.approved
        else:
            req.status = RequestStatus.in_review

    db.commit()
    db.refresh(req)
    return req
