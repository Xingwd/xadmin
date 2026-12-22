import uuid
from collections.abc import Callable, Generator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core import security
from app.core.audit import set_audit_actor, set_audit_permission_code
from app.core.authorization import has_all_permissions, has_any_permission
from app.core.config import settings
from app.core.db import engine
from app.core.security import LOGIN_ACCESS_TOKEN_PATH
from app.models.security import TokenPayload
from app.models.user import User

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}{LOGIN_ACCESS_TOKEN_PATH}"
)


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _forbidden() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Not enough permissions",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(session: SessionDep, token: TokenDep, request: Request) -> User:
    """Authenticate the caller. Authorization is never decided here."""
    try:
        payload = security.decode_token(token)
        token_data = TokenPayload(**payload)
    except InvalidTokenError, ValidationError:
        raise _unauthorized("Could not validate credentials")
    try:
        user_id = uuid.UUID(token_data.sub) if token_data.sub else None
    except ValueError:
        user_id = None
    if user_id is None:
        raise _unauthorized("Could not validate credentials")
    user = session.get(User, user_id)
    if not user:
        raise _unauthorized("Could not validate credentials")
    if not user.is_active:
        raise _unauthorized("Inactive user")
    # 操作日志快照：此时取的是鉴权时刻的邮箱，后续删号/改邮箱不影响归属
    set_audit_actor(request, id=user.id, email=user.email)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(*codes: str) -> Callable[..., User]:
    """The single authorization entry point.

    Callers must hold every requested permission. Superusers bypass the check
    here and only here (through ``has_all_permissions``).
    """

    def dependency(
        session: SessionDep,
        current_user: CurrentUser,
        request: Request,
    ) -> User:
        if codes:
            # 供操作日志使用；在鉴权失败前写入，403 也能记录到权限码
            set_audit_permission_code(request, codes[0])
        if not has_all_permissions(session=session, user=current_user, codes=codes):
            raise _forbidden()
        return current_user

    return dependency


def require_any_permission(*codes: str) -> Callable[..., User]:
    """Authorize callers holding at least one of the requested permissions."""

    def dependency(
        session: SessionDep,
        current_user: CurrentUser,
        request: Request,
    ) -> User:
        if codes:
            set_audit_permission_code(request, codes[0])
        if not has_any_permission(session=session, user=current_user, codes=codes):
            raise _forbidden()
        return current_user

    return dependency
