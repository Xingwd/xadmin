import re
import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.api.common import check_order_params
from app.api.deps import SessionDep, require_any_permission, require_permission
from app.core.permissions import SYSTEM_PERMISSION_CODES, PermissionCode
from app.crud import menu as menu_crud
from app.crud import permission as crud
from app.models.common import Message
from app.models.permission import (
    Permission,
    PermissionCreate,
    PermissionOption,
    PermissionOrigin,
    PermissionPublic,
    PermissionsPublic,
    PermissionUpdate,
)
from app.models.query import OrderParams, PaginationParams

router = APIRouter()

CODE_PATTERN = re.compile(r"^[a-z][a-z0-9-]*(:[a-z][a-z0-9-]*){2}$")


def _menu_titles(session: Session) -> dict[uuid.UUID, str]:
    return {
        menu.id: menu.title
        for menu in menu_crud.get_menus(session=session)
        if menu.id is not None
    }


def _menu_title(
    menu_id: uuid.UUID | None, menu_titles: dict[uuid.UUID, str]
) -> str | None:
    return menu_titles.get(menu_id) if menu_id is not None else None


def _to_public(
    permission: Permission, menu_titles: dict[uuid.UUID, str]
) -> PermissionPublic:
    return PermissionPublic(
        **permission.model_dump(),
        menu_title=_menu_title(permission.menu_id, menu_titles),
    )


@router.get(
    "/options",
    dependencies=[
        Depends(
            require_any_permission(
                PermissionCode.SYSTEM_PERMISSION_READ.value,
                PermissionCode.SYSTEM_ROLE_READ.value,
                PermissionCode.SYSTEM_ROLE_CREATE.value,
                PermissionCode.SYSTEM_ROLE_UPDATE.value,
                PermissionCode.SYSTEM_MENU_READ.value,
                PermissionCode.SYSTEM_MENU_CREATE.value,
                PermissionCode.SYSTEM_MENU_UPDATE.value,
            )
        )
    ],
    response_model=Sequence[PermissionOption],
)
def read_permission_options(session: SessionDep) -> Sequence[PermissionOption]:
    """
    Read active permissions for selector controls.
    """
    titles = _menu_titles(session)
    return [
        PermissionOption(
            id=permission.id,
            code=permission.code,
            title=permission.title,
            origin=permission.origin,
            menu_id=permission.menu_id,
            menu_title=_menu_title(permission.menu_id, titles),
        )
        for permission in crud.get_active_permissions(session=session)
    ]


@router.get(
    "/",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_PERMISSION_READ.value))
    ],
    response_model=PermissionsPublic,
)
def read_permissions(
    session: SessionDep,
    pagination: PaginationParams = Depends(),
    order: OrderParams = Depends(),
    origin: PermissionOrigin | None = Query(default=None),
    active_only: bool = Query(default=True),
    quick_search: str | None = Query(default=None),
) -> PermissionsPublic:
    """
    Read the permission catalog.
    """
    check_order_params(Permission, order)

    permissions, count = crud.get_permissions(
        session=session,
        pagination=pagination,
        origin=origin,
        active_only=active_only,
        quick_search=quick_search,
        order_by=order.order_by or "code",
        order_direction=order.order_direction,
    )
    titles = _menu_titles(session)
    return PermissionsPublic(
        data=[_to_public(permission, titles) for permission in permissions],
        count=count,
    )


@router.post(
    "/",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_PERMISSION_CREATE.value))
    ],
    response_model=Message,
    status_code=201,
)
def create_permission(
    *, session: SessionDep, permission_in: PermissionCreate
) -> Message:
    """
    Create a UI-only permission. System permissions are code-defined and cannot
    be created through the API.
    """
    if not CODE_PATTERN.match(permission_in.code):
        raise HTTPException(
            status_code=400,
            detail="Permission code must look like <domain>:<resource>:<action>",
        )
    if permission_in.code in SYSTEM_PERMISSION_CODES:
        raise HTTPException(
            status_code=409, detail="Permission code belongs to a system permission"
        )
    if crud.get_permission_by_code(session=session, code=permission_in.code):
        raise HTTPException(status_code=409, detail="Permission code already exists")
    if permission_in.menu_id is not None:
        if menu_crud.get_menu_by_id(session=session, id=permission_in.menu_id) is None:
            raise HTTPException(status_code=400, detail="Menu not found")

    crud.create_custom_permission(
        session=session,
        code=permission_in.code,
        title=permission_in.title,
        description=permission_in.description,
        menu_id=permission_in.menu_id,
    )
    return Message(message="Permission created successfully")


@router.put(
    "/{id}",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_PERMISSION_UPDATE.value))
    ],
    response_model=Message,
)
def update_permission(
    *, session: SessionDep, id: uuid.UUID, permission_in: PermissionUpdate
) -> Message:
    """
    Update the display metadata of a permission. Its code and existence are
    owned by the code registry for system permissions.
    """
    permission = crud.get_permission_by_id(session=session, id=id)
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission not found")
    if permission_in.menu_id is not None:
        if menu_crud.get_menu_by_id(session=session, id=permission_in.menu_id) is None:
            raise HTTPException(status_code=400, detail="Menu not found")

    crud.update_permission_metadata(
        session=session,
        permission=permission,
        data=permission_in.model_dump(exclude_unset=True),
    )
    return Message(message="Permission updated successfully")


@router.delete(
    "/{id}",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_PERMISSION_DELETE.value))
    ],
    response_model=Message,
)
def delete_permission(session: SessionDep, id: uuid.UUID) -> Message:
    """
    Delete a UI-only permission. System permissions cannot be deleted.
    """
    permission = crud.get_permission_by_id(session=session, id=id)
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission not found")
    if permission.origin == PermissionOrigin.system:
        raise HTTPException(
            status_code=400, detail="System permissions cannot be deleted"
        )
    if (
        menu_crud.count_menus_linked_to_permission(session=session, permission_id=id)
        > 0
    ):
        raise HTTPException(
            status_code=409,
            detail="Permission is still referenced by a menu",
        )
    crud.delete_custom_permission(session=session, permission=permission)
    return Message(message="Permission deleted successfully")
