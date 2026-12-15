import json
from collections.abc import Callable, Generator, Sequence
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core.config import settings
from app.core.db import engine
from app.core.security import decode_token
from app.crud.permission import has_permission
from app.models.query import CommonSearchParam
from app.models.security import TokenPayload
from app.models.user import User

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token",
)


def get_db() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def get_current_user(
    session: SessionDep,
    token: TokenDep,
    request: Request,
) -> User:
    """Authenticate the caller. Authorization is never decided here."""
    try:
        payload = decode_token(token)
        token_data = TokenPayload(**payload)
    except (InvalidTokenError, ValidationError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = session.get(User, token_data.sub)
    if not user:
        # 令牌指向的用户已不存在（例如数据重置后仍携带旧 token）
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

    # 提供给下游使用
    request.state.user = user
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(*codes: str) -> Callable[..., User]:
    """The single authorization entry point.

    Callers must hold every requested permission. Superusers bypass the check
    here and only here.
    """

    def dependency(
        session: SessionDep,
        current_user: CurrentUser,
        request: Request,
    ) -> User:
        if codes:
            # 供操作日志使用；在鉴权失败前写入，403 也能记录到操作码
            request.state.permission_code = codes[0]
        if not current_user.is_superuser:
            missing = [
                code
                for code in codes
                if not has_permission(session=session, user=current_user, code=code)
            ]
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not enough permissions",
                    headers={"WWW-Authenticate": "Bearer"},
                )
        return current_user

    return dependency


def require_any_permission(*codes: str) -> Callable[..., User]:
    """Authorize callers holding at least one of the requested permissions.

    Used for shared selector endpoints (options lists) that several admin
    pages need with different primary permissions.
    """

    def dependency(
        session: SessionDep,
        current_user: CurrentUser,
    ) -> User:
        if not current_user.is_superuser and not any(
            has_permission(session=session, user=current_user, code=code)
            for code in codes
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return current_user

    return dependency


def build_common_search_params(
    common_search: str | None = None,
) -> Sequence[CommonSearchParam]:
    return (
        [CommonSearchParam(**item) for item in json.loads(common_search)]
        if common_search
        else []
    )
