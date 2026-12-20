"""Shared API dependencies: DB session, current user, role checks, pagination."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import get_db

DbSession = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)

# A guest token may only read; every other method is refused before any route runs.
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def is_guest(request: Request) -> bool:
    """True when the request was authenticated with a read-only guest token."""
    return bool(getattr(request.state, "guest", False))


def get_current_user(
    request: Request,
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if creds is None:
        raise unauthorized
    try:
        payload = decode_access_token(creds.credentials)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    if payload.get("guest") is True:
        s = get_settings()
        # Turning guest mode off, or pointing it at another account, revokes guest tokens.
        if not s.guest_demo_enabled or user.email.lower() != s.guest_demo_email.lower():
            raise unauthorized
        if request.method not in SAFE_METHODS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The guest demo is read-only. Run the project locally to make changes.",
            )
        request.state.guest = True
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str) -> Callable[[User], User]:
    def _check(user: CurrentUser) -> User:
        if user.role.name not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return user

    return _check


@dataclass(frozen=True)
class Page:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination(
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page:
    return Page(page=page, page_size=page_size)


PageParams = Annotated[Page, Depends(pagination)]
