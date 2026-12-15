from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.common import check_order_params
from app.api.deps import (
    CurrentUser,
    SessionDep,
    build_common_search_params,
    require_permission,
)
from app.core.audit import audit
from app.core.config import settings
from app.core.permissions import PermissionCode
from app.crud import menu as menu_crud
from app.crud import permission as permission_crud
from app.crud import role as role_crud
from app.crud import user as crud
from app.models import Message
from app.models.operation_log import OperationLogsPublic
from app.models.query import CommonSearchParam, OrderParams, PaginationParams
from app.models.user import (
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
    quick_search: str = Query(None, description="Quick search"),
    common_search: Sequence[CommonSearchParam] = Depends(build_common_search_params),
) -> UsersPublic:
    """
    Read users
    """
    check_order_params(User, order)

    return crud.get_users(
        session=session,
        pagination=pagination,
        order_by=order.order_by or "id",
        order_direction=order.order_direction,
        quick_search=quick_search,
        common_search=common_search,
    )


@router.get("/home", response_model=UserHome)
@audit("首页")
def read_user_home(session: SessionDep, current_user: CurrentUser) -> UserHome:
    """
    Read current user home data. Authentication only.
    """
    return crud.get_user_home(session=session, user=current_user)


@router.get("/operation-logs", response_model=OperationLogsPublic)
@audit("个人操作日志")
def read_user_operation_logs(
    session: SessionDep,
    current_user: CurrentUser,
    pagination: PaginationParams = Depends(),
) -> OperationLogsPublic:
    """
    Read current user operation logs. Authentication only.
    """
    if current_user.id is None:
        raise HTTPException(status_code=400, detail="Current user id is missing")
    return crud.get_user_logs(
        session=session,
        pagination=pagination,
        user_id=current_user.id,
    )


@router.get("/me", response_model=UserMePublic)
@audit("查看个人信息")
def read_user_me(session: SessionDep, current_user: CurrentUser) -> UserMePublic:
    """
    Read the current user with its effective permissions and menu tree.
    Authentication only: this is the bootstrap endpoint the frontend needs
    before it can render anything.
    """
    return UserMePublic(
        **current_user.model_dump(),
        permissions=permission_crud.get_user_permissions(
            session=session, user=current_user
        ),
        menus=menu_crud.get_user_menus(session=session, user=current_user),
    )


@router.patch("/me", response_model=Message)
@audit("修改个人信息")
def update_user_me(
    *,
    session: SessionDep,
    user_in: UserUpdateMe,
    current_user: CurrentUser,
) -> Message:
    """
    Update own user. Authentication only.
    """
    db_user = session.get(User, current_user.id)
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    crud.update_user_me(session=session, db_user=db_user, user_update_me=user_in)
    return Message(message="User updated successfully")


@router.delete("/me", response_model=Message)
@audit("删除个人信息")
def delete_user_me(session: SessionDep, current_user: CurrentUser) -> Message:
    """
    Delete own user. Authentication only.
    """
    if current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="Super users are not allowed to delete themselves"
        )
    user = session.get(User, current_user.id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    crud.delete_user(session=session, user=user)
    return Message(message="User deleted successfully")


@router.post("/signup", response_model=Message, status_code=201)
@audit("注册")
def register_user(session: SessionDep, user_in: UserRegister) -> Message:
    """
    Create new user without the need to be logged in.
    """
    if not settings.OPEN_REGISTRATION:
        raise HTTPException(status_code=403, detail="Registration is closed")

    user = crud.get_user_by_username(session=session, username=user_in.username)
    if user:
        raise HTTPException(
            status_code=400,
            detail="The user with this username already exists in the system",
        )
    user_create = UserCreate.model_validate(
        user_in, update={"source": UserSource.signup}
    )
    crud.create_user(session=session, user_create=user_create)
    return Message(message="User registered successfully")


@router.get(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_READ.value))],
    response_model=UserPublic,
)
def read_user_by_id(id: int, session: SessionDep) -> UserPublic:
    """
    Read a specific user by id.
    """
    user = session.get(User, id)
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
    user = crud.get_user_by_username(session=session, username=user_in.username)
    if user:
        raise HTTPException(
            status_code=409,
            detail="The user with this username already exists in the system.",
        )
    user = crud.create_user(session=session, user_create=user_in)
    return UserPublic.model_validate(user)


@router.put(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_UPDATE.value))],
    response_model=UserPublic,
)
def update_user(*, session: SessionDep, id: int, user_in: UserUpdate) -> UserPublic:
    """
    Update user attributes. Role membership is managed through /{id}/roles.
    """
    db_user = session.get(User, id)
    if not db_user:
        raise HTTPException(
            status_code=404,
            detail="The user with this id does not exist in the system",
        )
    if user_in.username:
        existing_user = crud.get_user_by_username(
            session=session, username=user_in.username
        )
        if existing_user and existing_user.id != id:
            raise HTTPException(
                status_code=409, detail="User with this username already exists"
            )
    db_user = crud.update_user(session=session, db_user=db_user, user_update=user_in)
    return UserPublic.model_validate(db_user)


@router.delete(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_USER_DELETE.value))],
    response_model=Message,
)
def delete_user(session: SessionDep, id: int, current_user: CurrentUser) -> Message:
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
    *, session: SessionDep, id: int, body: UserRolesUpdate
) -> Message:
    """
    Replace the role membership of a user.
    """
    user = session.get(User, id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role_crud.set_user_roles(session=session, user=user, role_ids=body.role_ids)
    return Message(message="User roles updated successfully")
