from __future__ import annotations

import enum
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class UserRole(str, enum.Enum):
    admin = "admin"
    manager = "manager"
    employee = "employee"


class RequestStatus(str, enum.Enum):
    pending = "pending"  # just created, waiting on approvals
    in_review = "in_review"  # some approvals completed, not finalized
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    users: Mapped[List["User"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    rules: Mapped[List["ApprovalRule"]] = relationship(back_populates="company", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("company_id", "email", name="uq_user_company_email"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.employee, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    company: Mapped[Company] = relationship(back_populates="users")

    manager_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    manager: Mapped[Optional["User"]] = relationship(remote_side="User.id")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    approvals: Mapped[List["Approval"]] = relationship(back_populates="approver")


class ApprovalRule(Base):
    __tablename__ = "approval_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    company: Mapped[Company] = relationship(back_populates="rules")

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text())

    is_manager_required: Mapped[bool] = mapped_column(Boolean, default=False)
    minimum_approval_percent: Mapped[int] = mapped_column(Integer, default=100)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    approvers: Mapped[List["ApprovalRuleApprover"]] = relationship(
        back_populates="rule", cascade="all, delete-orphan", order_by="ApprovalRuleApprover.position"
    )

    __table_args__ = (
        CheckConstraint("minimum_approval_percent >= 0 AND minimum_approval_percent <= 100", name="ck_rule_min_percent_range"),
    )


class ApprovalRuleApprover(Base):
    __tablename__ = "approval_rule_approvers"
    __table_args__ = (
        UniqueConstraint("rule_id", "user_id", name="uq_rule_user"),
        UniqueConstraint("rule_id", "position", name="uq_rule_position"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("approval_rules.id", ondelete="CASCADE"))
    rule: Mapped[ApprovalRule] = relationship(back_populates="approvers")

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user: Mapped[User] = relationship()

    position: Mapped[int] = mapped_column(Integer, default=1)  # 1-based sequence
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)


class ExpenseRequest(Base):
    __tablename__ = "expense_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user: Mapped[User] = relationship()

    rule_id: Mapped[int] = mapped_column(ForeignKey("approval_rules.id"))
    rule: Mapped[ApprovalRule] = relationship()

    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    description: Mapped[Optional[str]] = mapped_column(Text())

    status: Mapped[RequestStatus] = mapped_column(Enum(RequestStatus), default=RequestStatus.pending)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    approvals: Mapped[List["Approval"]] = relationship(back_populates="request", cascade="all, delete-orphan")


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint("request_id", "approver_id", name="uq_request_approver"),
        UniqueConstraint("request_id", "sequence_position", name="uq_request_sequence"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("expense_requests.id", ondelete="CASCADE"))
    request: Mapped[ExpenseRequest] = relationship(back_populates="approvals")

    approver_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    approver: Mapped[User] = relationship(back_populates="approvals")

    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    sequence_position: Mapped[int] = mapped_column(Integer, default=1)  # 1-based sequence

    status: Mapped[ApprovalStatus] = mapped_column(Enum(ApprovalStatus), default=ApprovalStatus.pending)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
