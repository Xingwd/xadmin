from collections.abc import Callable, Generator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core.authorization import (
    has_all_permissions,
    has_any_permission,
    is_superuser,
)
from app.core.config import settings
from app.core.db import engine
from app.core.security import decode_token
from app.models import TokenPayload, User

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def get_current_user(session: SessionDep, token: TokenDep, request: Request) -> User:
    """Authenticate the caller. Authorization is never decided here."""
    try:
        payload = decode_token(token)
        token_data = TokenPayload(**payload)
    except InvalidTokenError, ValidationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = session.get(User, token_data.sub)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive user",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # 供审计中间件读取操作人；授权判断不依赖它
    request.state.user = user
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(*codes: str) -> Callable[..., User]:
    """The single authorization entry point.

    Callers must hold every requested permission. Superusers bypass the check
    through ``core.authorization`` and nowhere else.
    """

    def dependency(
        session: SessionDep, current_user: CurrentUser, request: Request
    ) -> User:
        if codes:
            # 供审计中间件使用；在鉴权失败前写入，403 也能记录操作码
            request.state.permission_code = codes[0]
        if not has_all_permissions(session=session, user=current_user, codes=codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return current_user

    return dependency


def require_any_permission(*codes: str) -> Callable[..., User]:
    """Authorize callers holding at least one of the requested permissions."""

    def dependency(session: SessionDep, current_user: CurrentUser) -> User:
        if not has_any_permission(session=session, user=current_user, codes=codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return current_user

    return dependency


def get_current_active_superuser(current_user: CurrentUser) -> User:
    """Legacy superuser-only dependency kept for endpoints outside RBAC."""
    if not is_superuser(current_user):
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user
