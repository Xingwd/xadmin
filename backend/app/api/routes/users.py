import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import col, delete, func, select

from app import crud
from app.api.common import check_order_field
from app.api.deps import CurrentUser, SessionDep, require_permission
from app.core.authorization import (
    get_user_permissions,
    has_all_permissions,
    is_superuser,
)
from app.core.config import settings
from app.core.permissions import PermissionCode
from app.core.security import get_password_hash, verify_password
from app.crud import menu as menu_crud
from app.crud import operation_log as operation_log_crud
from app.crud import role as role_crud
from app.models import (
    Item,
    Message,
    OperationLogsPublic,
    UpdatePassword,
    User,
    UserCreate,
    UserMePublic,
    UserPublic,
    UserRegister,
    UserRolesUpdate,
    UsersPublic,
    UserUpdate,
    UserUpdateMe,
)
from app.models.query import OrderDirection
from app.utils import generate_new_account_email, send_email

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_READ.value))],
    response_model=UsersPublic,
)
def read_users(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    order_by: str | None = Query(None),
    order_direction: OrderDirection = Query(OrderDirection.desc),
    quick_search: str | None = Query(None, description="Quick search"),
) -> Any:
    """Retrieve users."""
    check_order_field(User, order_by)

    where_clause: list[Any] = []
    if quick_search:
        where_clause.append(
            col(User.email).like(f"%{quick_search}%")
            | col(User.username).like(f"%{quick_search}%")
            | col(User.full_name).like(f"%{quick_search}%")
        )

    count_statement = select(func.count()).select_from(User).where(*where_clause)
    count = session.exec(count_statement).one()

    order_column = getattr(User, order_by or "created_at")
    statement = (
        select(User)
        .where(*where_clause)
        .order_by(
            order_column.desc()
            if order_direction == OrderDirection.desc
            else order_column.asc()
        )
        .offset(skip)
        .limit(limit)
    )
    users = session.exec(statement).all()

    users_public = [UserPublic.model_validate(user) for user in users]
    return UsersPublic(data=users_public, count=count)


@router.post(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_CREATE.value))],
    response_model=UserPublic,
)
def create_user(
    *, session: SessionDep, current_user: CurrentUser, user_in: UserCreate
) -> Any:
    """Create new user. Only superusers may grant the superuser flag."""
    if user_in.is_superuser and not is_superuser(current_user):
        raise HTTPException(
            status_code=403, detail="Only superusers can create superusers"
        )
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=400,
            detail="The user with this email already exists in the system.",
        )
    if user_in.username:
        existing = crud.get_user_by_username(session=session, username=user_in.username)
        if existing:
            raise HTTPException(
                status_code=409,
                detail="The user with this username already exists in the system.",
            )

    user = crud.create_user(session=session, user_create=user_in)
    if settings.emails_enabled and user_in.email:
        email_data = generate_new_account_email(
            email_to=user_in.email,
            username=user_in.username or user_in.email,
            password=user_in.password,
        )
        send_email(
            email_to=user_in.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )
    return user


@router.get("/operation-logs", response_model=OperationLogsPublic)
def read_my_operation_logs(
    session: SessionDep,
    current_user: CurrentUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    order_direction: OrderDirection = Query(OrderDirection.desc),
) -> OperationLogsPublic:
    """Read the current user's own operation logs. Authentication only."""
    if current_user.id is None:
        raise HTTPException(status_code=400, detail="Current user id is missing")
    return operation_log_crud.get_user_operation_logs(
        session=session,
        user_id=current_user.id,
        skip=skip,
        limit=limit,
        order_direction=order_direction,
    )


@router.get("/me", response_model=UserMePublic)
def read_user_me(session: SessionDep, current_user: CurrentUser) -> Any:
    """Get current user with effective permissions and visible menu tree."""
    return UserMePublic(
        **current_user.model_dump(),
        permissions=get_user_permissions(session=session, user=current_user),
        menus=menu_crud.get_user_menus(session=session, user=current_user),
    )


@router.patch("/me", response_model=UserMePublic)
def update_user_me(
    *, session: SessionDep, user_in: UserUpdateMe, current_user: CurrentUser
) -> Any:
    """Update own user."""
    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != current_user.id:
            raise HTTPException(
                status_code=409, detail="User with this email already exists"
            )
    crud.update_user_me(session=session, db_user=current_user, user_in=user_in)
    return UserMePublic(
        **current_user.model_dump(),
        permissions=get_user_permissions(session=session, user=current_user),
        menus=menu_crud.get_user_menus(session=session, user=current_user),
    )


@router.patch("/me/password", response_model=Message)
def update_password_me(
    *, session: SessionDep, body: UpdatePassword, current_user: CurrentUser
) -> Any:
    """Update own password."""
    verified, _ = verify_password(body.current_password, current_user.hashed_password)
    if not verified:
        raise HTTPException(status_code=400, detail="Incorrect password")
    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=400, detail="New password cannot be the same as the current one"
        )
    hashed_password = get_password_hash(body.new_password)
    current_user.hashed_password = hashed_password
    session.add(current_user)
    session.commit()
    return Message(message="Password updated successfully")


@router.delete("/me", response_model=Message)
def delete_user_me(session: SessionDep, current_user: CurrentUser) -> Any:
    """Delete own user."""
    if is_superuser(current_user):
        raise HTTPException(
            status_code=403, detail="Super users are not allowed to delete themselves"
        )
    crud.delete_user(session=session, user=current_user)
    return Message(message="User deleted successfully")


@router.post("/signup", response_model=UserPublic)
def register_user(session: SessionDep, user_in: UserRegister) -> Any:
    """Create new user without the need to be logged in."""
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=400,
            detail="The user with this email already exists in the system",
        )
    user_create = UserCreate.model_validate(user_in)
    user = crud.create_user(session=session, user_create=user_create)
    return user


@router.get(
    "/{user_id}",
    response_model=UserPublic,
)
def read_user_by_id(
    user_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> Any:
    """Get a specific user by id. Self-access is an authenticated request."""
    user = session.get(User, user_id)
    if user == current_user:
        return user
    if not has_all_permissions(
        session=session,
        user=current_user,
        codes=[PermissionCode.SYSTEM_USER_READ.value],
    ):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch(
    "/{user_id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_UPDATE.value))],
    response_model=UserPublic,
)
def update_user(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    user_id: uuid.UUID,
    user_in: UserUpdate,
) -> Any:
    """Update a user. Only superusers may change the superuser flag."""
    if user_in.is_superuser is not None and not is_superuser(current_user):
        raise HTTPException(
            status_code=403, detail="Only superusers can change the superuser flag"
        )
    db_user = session.get(User, user_id)
    if not db_user:
        raise HTTPException(
            status_code=404,
            detail="The user with this id does not exist in the system",
        )
    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != user_id:
            raise HTTPException(
                status_code=409, detail="User with this email already exists"
            )
    if user_in.username:
        existing_username = crud.get_user_by_username(
            session=session, username=user_in.username
        )
        if existing_username and existing_username.id != user_id:
            raise HTTPException(
                status_code=409, detail="User with this username already exists"
            )

    db_user = crud.update_user(session=session, db_user=db_user, user_in=user_in)
    return db_user


@router.delete(
    "/{user_id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_DELETE.value))],
    response_model=Message,
)
def delete_user(
    session: SessionDep, current_user: CurrentUser, user_id: uuid.UUID
) -> Message:
    """Delete a user."""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user == current_user:
        raise HTTPException(
            status_code=403, detail="Super users are not allowed to delete themselves"
        )
    statement = delete(Item).where(col(Item.owner_id) == user_id)
    session.exec(statement)
    crud.delete_user(session=session, user=user)
    return Message(message="User deleted successfully")


@router.put(
    "/{user_id}/roles",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_UPDATE.value))],
    response_model=Message,
)
def replace_user_roles(
    *, session: SessionDep, user_id: uuid.UUID, body: UserRolesUpdate
) -> Message:
    """Replace the role membership of a user."""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role_crud.set_user_roles(session=session, user=user, role_ids=body.role_ids)
    return Message(message="User roles updated successfully")
