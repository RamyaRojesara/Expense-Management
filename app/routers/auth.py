from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..auth import create_access_token, get_password_hash, verify_password
from ..database import get_db
from ..models import Company, User, UserRole

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/admin-signup", response_model=schemas.Token)
def admin_signup(payload: dict, db: Session = Depends(get_db)):
    name = payload.get("company_name")
    email = payload.get("email")
    password = payload.get("password")
    currency = payload.get("currency", "USD")

    if not all([name, email, password]):
        raise HTTPException(status_code=422, detail="company_name, email, password required")

    # Create company
    company = Company(name=name, currency=currency)
    db.add(company)
    try:
        db.flush()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="Company may already exist")

    # Create admin user
    user = User(
        email=email,
        full_name=payload.get("full_name"),
        hashed_password=get_password_hash(password),
        role=UserRole.admin,
        company_id=company.id,
    )
    db.add(user)
    db.commit()

    token = create_access_token(subject=str(user.id), company_id=company.id)
    return schemas.Token(access_token=token)


@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    stmt = select(User).where(User.email == form_data.username)
    user = db.scalar(stmt)
    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")
    token = create_access_token(subject=str(user.id), company_id=user.company_id)
    return schemas.Token(access_token=token)
