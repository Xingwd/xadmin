import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.common import check_order_params
from app.api.deps import CurrentUser, SessionDep, require_permission
from app.core.audit import audit
from app.core.authorization import get_user_permissions
from app.core.config import settings
from app.core.permissions import PermissionCode
from app.core.security import get_password_hash, verify_password
from app.crud import menu as menu_crud
from app.crud import operation_log as operation_log_crud
from app.crud import role as role_crud
from app.crud import user as crud
from app.models.common import Message
from app.models.operation_log import OperationLogsPublic
from app.models.query import OrderParams, PaginationParams
from app.models.user import (
    UpdatePassword,
    User,
    UserCreate,
    UserHome,
    UserMePublic,
    UserPublic,
    UserRegister,
    UserRolesUpdate,
    UserSource,
    UsersPublic,
    UserUpdate,
    UserUpdateMe,
)
from app.utils import generate_new_account_email, send_email

router = APIRouter()


@router.get(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_READ.value))],
    response_model=UsersPublic,
)
def read_users(
    session: SessionDep,
    pagination: PaginationParams = Depends(),
    order: OrderParams = Depends(),
    quick_search: str | None = Query(default=None, description="Quick search"),
) -> UsersPublic:
    """
    Retrieve users.
    """
    check_order_params(User, order)
    return crud.get_users(
        session=session,
        pagination=pagination,
        order_by=order.order_by or "created_at",
        order_direction=order.order_direction,
        quick_search=quick_search,
    )


@router.get("/me", response_model=UserMePublic)
def read_user_me(session: SessionDep, current_user: CurrentUser) -> UserMePublic:
    """
    Current user with effective permissions and menu tree. Authentication only:
    this is the frontend bootstrap contract.
    """
    return UserMePublic(
        **UserPublic.model_validate(current_user).model_dump(),
        permissions=get_user_permissions(session=session, user=current_user),
        menus=menu_crud.get_user_menus(session=session, user=current_user),
    )


@router.get("/home", response_model=UserHome)
def read_user_home(session: SessionDep, current_user: CurrentUser) -> UserHome:
    """
    Current user's dashboard statistics. Authentication only: every user
    sees only their own data.
    """
    return crud.get_user_home(session=session, user=current_user)


@router.get("/operation-logs", response_model=OperationLogsPublic)
def read_user_operation_logs(
    session: SessionDep,
    current_user: CurrentUser,
    pagination: PaginationParams = Depends(),
) -> OperationLogsPublic:
    """
    Current user's own operation logs, newest first. Authentication only.
    """
    return operation_log_crud.get_user_operation_logs(
        session=session,
        user_id=current_user.id,
        pagination=pagination,
    )


@router.patch("/me", response_model=UserPublic)
@audit("修改个人信息")
def update_user_me(
    *, session: SessionDep, user_in: UserUpdateMe, current_user: CurrentUser
) -> UserPublic:
    """
    Update own user.
    """
    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != current_user.id:
            raise HTTPException(
                status_code=409, detail="User with this email already exists"
            )
    db_user = crud.update_user_me(
        session=session, db_user=current_user, user_in=user_in
    )
    return UserPublic.model_validate(db_user)


@router.patch("/me/password", response_model=Message)
@audit("修改密码")
def update_password_me(
    *, session: SessionDep, body: UpdatePassword, current_user: CurrentUser
) -> Message:
    """
    Update own password; the current password must be provided.
    """
    verified, _ = verify_password(body.current_password, current_user.hashed_password)
    if not verified:
        raise HTTPException(status_code=400, detail="Incorrect password")
    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=400, detail="New password cannot be the same as the current one"
        )
    current_user.hashed_password = get_password_hash(body.new_password)
    session.add(current_user)
    session.commit()
    return Message(message="Password updated successfully")


@router.delete("/me", response_model=Message)
@audit("删除个人信息")
def delete_user_me(session: SessionDep, current_user: CurrentUser) -> Message:
    """
    Delete own user.
    """
    if current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="Super users are not allowed to delete themselves"
        )
    session.delete(current_user)
    session.commit()
    return Message(message="User deleted successfully")


@router.post("/signup", response_model=UserPublic, status_code=201)
def register_user(session: SessionDep, user_in: UserRegister) -> UserPublic:
    """
    Create new user without the need to be logged in.
    """
    if not settings.OPEN_REGISTRATION:
        raise HTTPException(status_code=403, detail="Registration is closed")
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=400,
            detail="The user with this email already exists in the system",
        )
    user_create = UserCreate.model_validate(
        user_in, update={"source": UserSource.signup}
    )
    user = crud.create_user(session=session, user_create=user_create)
    return UserPublic.model_validate(user)


@router.get(
    "/{user_id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_READ.value))],
    response_model=UserPublic,
)
def read_user_by_id(user_id: uuid.UUID, session: SessionDep) -> UserPublic:
    """
    Get a specific user by id.
    """
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return UserPublic.model_validate(user)


@router.post(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_CREATE.value))],
    response_model=UserPublic,
    status_code=201,
)
def create_user(*, session: SessionDep, user_in: UserCreate) -> UserPublic:
    """
    Create new user.
    """
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=409,
            detail="The user with this email already exists in the system.",
        )
    user = crud.create_user(session=session, user_create=user_in)
    if settings.emails_enabled and user_in.email:
        email_data = generate_new_account_email(
            email_to=user_in.email, username=user_in.email, password=user_in.password
        )
        send_email(
            email_to=user_in.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )
    return UserPublic.model_validate(user)


@router.put(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_UPDATE.value))],
    response_model=UserPublic,
)
def update_user(
    *, session: SessionDep, id: uuid.UUID, user_in: UserUpdate
) -> UserPublic:
    """
    Update a user. Role membership is managed through ``/{id}/roles``.
    """
    db_user = session.get(User, id)
    if not db_user:
        raise HTTPException(
            status_code=404,
            detail="The user with this id does not exist in the system",
        )
    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != id:
            raise HTTPException(
                status_code=409, detail="User with this email already exists"
            )
    db_user = crud.update_user(session=session, db_user=db_user, user_in=user_in)
    return UserPublic.model_validate(db_user)


@router.delete(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_DELETE.value))],
    response_model=Message,
)
def delete_user(
    session: SessionDep, current_user: CurrentUser, id: uuid.UUID
) -> Message:
    """
    Delete a user.
    """
    user = session.get(User, id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user == current_user:
        raise HTTPException(
            status_code=403, detail="Users are not allowed to delete themselves"
        )
    crud.delete_user(session=session, user=user)
    return Message(message="User deleted successfully")


@router.put(
    "/{id}/roles",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_UPDATE.value))],
    response_model=Message,
)
def replace_user_roles(
    *, session: SessionDep, id: uuid.UUID, body: UserRolesUpdate
) -> Message:
    """
    Replace the role membership of a user.
    """
    user = session.get(User, id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role_crud.set_user_roles(session=session, user=user, role_ids=body.role_ids)
    return Message(message="User roles updated successfully")
