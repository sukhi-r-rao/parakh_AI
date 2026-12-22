"""Who is making the request, when they are signed in. Signing in is always optional to upload."""

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.db.models import User
from app.db.session import get_session
from app.schemas.errors import AppError, ErrorCode
from app.services import auth


def identify(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> None:
    """Note the signed-in user on the request's database session.

    A bad or expired token is refused rather than treated as anonymous, so a signed-in
    person's check is never silently left out of their history.
    """
    if not authorization:
        return
    scheme, _, token = authorization.partition(" ")
    user_id = auth.read_token(token, "access") if scheme.lower() == "bearer" else None
    user = session.get(User, user_id) if user_id else None
    if user is None or user.deleted_at:
        raise AppError(ErrorCode.UNAUTHORIZED, "Please sign in again.")
    session.info["user_id"] = user.id


def signed_in(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> User:
    """The signed-in user, or a 401 for routes that need an account."""
    scheme, _, token = (authorization or "").partition(" ")
    user_id = auth.read_token(token, "access") if scheme.lower() == "bearer" else None
    user = session.get(User, user_id) if user_id else None
    if user is None or user.deleted_at:
        raise AppError(ErrorCode.UNAUTHORIZED, "Please sign in again.")
    return user
