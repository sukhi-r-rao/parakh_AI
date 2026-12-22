"""Sign-up, sign-in, token refresh and sign-out."""

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.orm import Session as Database

from app.api.deps import signed_in
from app.config import get_settings
from app.db.models import User
from app.db.session import get_session
from app.ratelimit import auth_limit
from app.schemas.auth import AccountDeletion, Credentials, NewAccount, Session
from app.schemas.errors import AppError, ErrorCode
from app.services import auth
from app.services.storage import Storage, get_storage

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE, PATH = "parakh_refresh", "/api/v1/auth"


def _start(response: Response, user: User) -> Session:
    response.set_cookie(
        COOKIE,
        auth.make_token(user.id, "refresh", auth.REFRESH_SECONDS),
        max_age=auth.REFRESH_SECONDS,
        path=PATH,
        httponly=True,
        samesite="lax",
        secure=get_settings().environment == "production",
    )
    access = auth.make_token(user.id, "access", auth.ACCESS_SECONDS)
    return Session(access_token=access, email=user.email, role=user.role)


@router.post("/register", status_code=201, response_model=Session)
@auth_limit
def register(
    request: Request,
    response: Response,
    body: NewAccount,
    database: Database = Depends(get_session),
) -> Session:
    return _start(response, auth.register(database, body.email, body.password))


@router.post("/login", response_model=Session)
@auth_limit
def login(
    request: Request,
    response: Response,
    body: Credentials,
    database: Database = Depends(get_session),
) -> Session:
    return _start(response, auth.authenticate(database, body.email, body.password))


@router.post("/refresh", response_model=Session)
def refresh(
    response: Response,
    parakh_refresh: str | None = Cookie(default=None),
    database: Database = Depends(get_session),
) -> Session:
    user_id = auth.read_token(parakh_refresh or "", "refresh")
    user = database.get(User, user_id) if user_id else None
    if user is None or user.deleted_at:
        raise AppError(ErrorCode.UNAUTHORIZED, "Please sign in again.")
    return _start(response, user)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE, path=PATH)


@router.delete("/account", status_code=204)
@auth_limit
def delete_account(
    request: Request,
    response: Response,
    body: AccountDeletion,
    user: User = Depends(signed_in),
    database: Database = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> None:
    auth.delete_account(database, storage, user, body.password)
    response.delete_cookie(COOKIE, path=PATH)
