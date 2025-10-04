from __future__ import annotations

from fastapi import FastAPI

from .database import Base, engine
from .routers import auth as auth_router
from .routers import users as users_router
from .routers import rules as rules_router
from .routers import requests as requests_router


# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Expense Approval API")

app.include_router(auth_router.router)
app.include_router(users_router.router)
app.include_router(rules_router.router)
app.include_router(requests_router.router)


@app.get("/")
def root():
    return {"status": "ok"}
