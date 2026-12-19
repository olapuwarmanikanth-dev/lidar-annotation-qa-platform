from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, is_guest
from app.api.schemas import LoginIn, TokenOut, UserOut
from app.core.config import get_settings
from app.core.ratelimit import rate_limit
from app.core.security import create_access_token, verify_password
from app.db.models import User
from app.services import audit

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut, dependencies=[Depends(rate_limit("login", 5))])
def login(body: LoginIn, db: DbSession) -> TokenOut:
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    ok = verify_password(body.password, user.password_hash if user else None)
    if user is None or not ok or not user.is_active:
        audit.record(db, None, "auth.login_failed", "user", "-", {})
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token, expires_in = create_access_token(user.id, user.role.name)
    audit.record(db, user.id, "auth.login", "user", user.id, {})
    db.commit()
    return TokenOut(access_token=token, expires_in=expires_in)


@router.get("/guest")
def guest_status() -> dict[str, bool]:
    """Whether the read-only guest demo is available (the sign-in page shows a button)."""
    return {"enabled": get_settings().guest_demo_enabled}


@router.post(
    "/guest",
    response_model=TokenOut,
    dependencies=[Depends(rate_limit("guest", 20))],
)
def guest_login(db: DbSession) -> TokenOut:
    """Sign in as the configured read-only demo user, without a password.

    Refused unless guest mode is on and the account's role is viewer, so a misconfiguration
    can never hand out a session that could edit, review or administer.
    """
    s = get_settings()
    if not s.guest_demo_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    user = db.scalar(select(User).where(func.lower(User.email) == s.guest_demo_email.lower()))
    if user is None or not user.is_active or user.role.name != "viewer":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The guest demo is not available.",
        )
    token, expires_in = create_access_token(user.id, user.role.name, guest=True)
    audit.record(db, user.id, "auth.guest_login", "user", user.id, {})
    db.commit()
    return TokenOut(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser, request: Request) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name,
        is_guest=is_guest(request),
    )


@router.get("/users", response_model=list[UserOut])
def list_users(db: DbSession, _: CurrentUser) -> list[UserOut]:
    """Minimal user directory for the assignee picker."""
    users = db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.id))
    return [UserOut(id=u.id, email=u.email, full_name=u.full_name, role=u.role.name) for u in users]
