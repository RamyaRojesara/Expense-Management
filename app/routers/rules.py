from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import get_current_admin
from ..database import get_db
from ..models import ApprovalRule, ApprovalRuleApprover, User

router = APIRouter(prefix="/rules", tags=["rules"])


@router.post("/", response_model=schemas.RuleOut)
def create_rule(payload: schemas.RuleCreate, db: Session = Depends(get_db), admin: User = Depends(get_current_admin)):
    rule = ApprovalRule(
        company_id=admin.company_id,
        name=payload.name,
        description=payload.description,
        is_manager_required=payload.is_manager_required,
        minimum_approval_percent=payload.minimum_approval_percent,
    )
    db.add(rule)
    db.flush()

    for a in sorted(payload.approvers, key=lambda x: x.position):
        db.add(
            ApprovalRuleApprover(
                rule_id=rule.id,
                user_id=a.user_id,
                position=a.position,
                is_required=a.is_required,
            )
        )

    db.commit()
    db.refresh(rule)
    return rule


@router.get("/", response_model=list[schemas.RuleOut])
def list_rules(db: Session = Depends(get_db), admin: User = Depends(get_current_admin)):
    stmt = select(ApprovalRule).where(ApprovalRule.company_id == admin.company_id)
    return list(db.scalars(stmt).unique().all())


@router.get("/{rule_id}", response_model=schemas.RuleOut)
def get_rule(rule_id: int, db: Session = Depends(get_db), admin: User = Depends(get_current_admin)):
    rule = db.get(ApprovalRule, rule_id)
    if rule is None or rule.company_id != admin.company_id:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule


@router.put("/{rule_id}", response_model=schemas.RuleOut)
def update_rule(
    rule_id: int,
    payload: schemas.RuleUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    rule = db.get(ApprovalRule, rule_id)
    if rule is None or rule.company_id != admin.company_id:
        raise HTTPException(status_code=404, detail="Rule not found")

    if payload.name is not None:
        rule.name = payload.name
    if payload.description is not None:
        rule.description = payload.description
    if payload.is_manager_required is not None:
        rule.is_manager_required = payload.is_manager_required
    if payload.minimum_approval_percent is not None:
        rule.minimum_approval_percent = payload.minimum_approval_percent

    if payload.approvers is not None:
        db.execute(delete(ApprovalRuleApprover).where(ApprovalRuleApprover.rule_id == rule.id))
        for a in sorted(payload.approvers, key=lambda x: x.position):
            db.add(
                ApprovalRuleApprover(
                    rule_id=rule.id,
                    user_id=a.user_id,
                    position=a.position,
                    is_required=a.is_required,
                )
            )

    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db), admin: User = Depends(get_current_admin)):
    rule = db.get(ApprovalRule, rule_id)
    if rule is None or rule.company_id != admin.company_id:
        raise HTTPException(status_code=404, detail="Rule not found")
    db.delete(rule)
    db.commit()
    return {"ok": True}
