from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field

from .models import UserRole, RequestStatus, ApprovalStatus


# Auth / Token
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str  # user id
    company_id: int
    exp: int


# Company
class CompanyBase(BaseModel):
    name: str
    currency: str = "USD"


class CompanyCreate(CompanyBase):
    pass


class CompanyOut(CompanyBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Users
class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    role: UserRole = UserRole.employee
    manager_id: Optional[int] = None


class UserCreate(UserBase):
    password: str = Field(min_length=8)


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    manager_id: Optional[int] = None
    password: Optional[str] = Field(default=None, min_length=8)
    is_active: Optional[bool] = None


class UserOut(UserBase):
    id: int
    is_active: bool
    company_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Rules
class RuleApproverIn(BaseModel):
    user_id: int
    position: int
    is_required: bool = False


class RuleCreate(BaseModel):
    name: str
    description: Optional[str] = None
    is_manager_required: bool = False
    minimum_approval_percent: int = Field(ge=0, le=100, default=100)
    approvers: List[RuleApproverIn] = []


class RuleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_manager_required: Optional[bool] = None
    minimum_approval_percent: Optional[int] = Field(default=None, ge=0, le=100)
    approvers: Optional[List[RuleApproverIn]] = None


class RuleApproverOut(BaseModel):
    id: int
    user_id: int
    position: int
    is_required: bool

    class Config:
        from_attributes = True


class RuleOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    is_manager_required: bool
    minimum_approval_percent: int
    company_id: int
    created_at: datetime
    approvers: List[RuleApproverOut]

    class Config:
        from_attributes = True


# Requests & Approvals
class ExpenseRequestCreate(BaseModel):
    rule_id: int
    amount: float
    description: Optional[str] = None


class ApprovalDecision(BaseModel):
    decision: ApprovalStatus  # approved or rejected


class ApprovalOut(BaseModel):
    id: int
    approver_id: int
    is_required: bool
    sequence_position: int
    status: ApprovalStatus
    decided_at: Optional[datetime]

    class Config:
        from_attributes = True


class ExpenseRequestOut(BaseModel):
    id: int
    user_id: int
    rule_id: int
    amount: float
    currency: str
    description: Optional[str]
    status: RequestStatus
    created_at: datetime
    updated_at: datetime
    approvals: List[ApprovalOut]

    class Config:
        from_attributes = True
