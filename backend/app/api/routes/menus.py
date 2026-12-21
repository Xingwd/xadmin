from collections.abc import Sequence
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import (
    CurrentUser,
    SessionDep,
    require_any_permission,
    require_permission,
)
from app.core.permissions import PermissionCode
from app.crud import menu as crud
from app.crud import permission as permission_crud
from app.models.common import Message
from app.models.menu import (
    Menu,
    MenuCreate,
    MenuItemType,
    MenuOption,
    MenuTreePublic,
    MenuTreesPublic,
    MenuUpdate,
    UserMenuTreePublic,
)
from app.models.query import PaginationParams

router = APIRouter()


def _validate_code(
    *, session: SessionDep, code: str | None, menu_id: UUID | None = None
) -> None:
    if not code:
        return
    existing = crud.get_menu_by_code(session=session, code=code)
    if existing and existing.id != menu_id:
        raise HTTPException(status_code=409, detail="Menu code already exists")


def _validate_parent(
    *, session: SessionDep, parent_id: UUID | None, menu_id: UUID | None = None
) -> None:
    if parent_id is None:
        return
    parent = crud.get_menu_by_id(session=session, id=parent_id)
    if parent is None:
        raise HTTPException(status_code=400, detail="Parent menu not found")
    if menu_id is None:
        return
    cursor: Menu | None = parent
    while cursor is not None:
        if cursor.id == menu_id:
            raise HTTPException(
                status_code=400, detail="Parent menu cannot be a descendant"
            )
        cursor = (
            crud.get_menu_by_id(session=session, id=cursor.parent_id)
            if cursor.parent_id is not None
            else None
        )


def _validate_visibility_permission(
    *, session: SessionDep, permission_id: UUID | None
) -> None:
    if permission_id is None:
        return
    if permission_crud.get_permission_by_id(session=session, id=permission_id) is None:
        raise HTTPException(status_code=400, detail="Visibility permission not found")


def _validate_item_type(
    *, menu_item_type: MenuItemType | None, component: str | None, url: str | None
) -> None:
    if menu_item_type == MenuItemType.tab and not component:
        raise HTTPException(status_code=400, detail="A tab menu requires a component")
    if menu_item_type in (MenuItemType.iframe, MenuItemType.link) and not url:
        raise HTTPException(
            status_code=400, detail="An iframe/link menu requires a url"
        )


def _default_tab_component(
    *,
    menu_item_type: MenuItemType | None,
    component: str | None,
    code: str,
) -> str | None:
    # 逻辑组件名约定等于菜单 code；tab 菜单省略 component 时由服务端补齐
    if menu_item_type == MenuItemType.tab and not component:
        return code
    return component


def _normalize_create(menu_in: MenuCreate) -> MenuCreate:
    component = _default_tab_component(
        menu_item_type=menu_in.menu_item_type,
        component=menu_in.component,
        code=menu_in.code,
    )
    if component != menu_in.component:
        return menu_in.model_copy(update={"component": component})
    return menu_in


@router.get(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_READ.value))],
    response_model=MenuTreesPublic,
)
def read_menus(
    session: SessionDep,
    pagination: PaginationParams = Depends(),
    quick_search: str | None = Query(default=None, description="Quick search"),
) -> MenuTreesPublic:
    """
    Read a page of the menu tree for menu management.
    """
    return crud.get_menu_trees(
        session=session,
        quick_search=quick_search,
        skip=pagination.skip,
        limit=pagination.limit,
    )


@router.get("/me", response_model=Sequence[UserMenuTreePublic])
def read_my_menus(
    session: SessionDep, current_user: CurrentUser
) -> Sequence[UserMenuTreePublic]:
    """
    Menu tree visible to the caller. Authentication only.

    A menu is visible when it is enabled and its ``visibility_permission`` is
    empty or held by the caller. Menu visibility only affects navigation; it
    does not authorize API access.
    """
    return crud.get_user_menus(session=session, user=current_user)


@router.get(
    "/options",
    dependencies=[
        Depends(
            require_any_permission(
                PermissionCode.SYSTEM_MENU_READ.value,
                PermissionCode.SYSTEM_MENU_CREATE.value,
                PermissionCode.SYSTEM_MENU_UPDATE.value,
                PermissionCode.SYSTEM_PERMISSION_READ.value,
                PermissionCode.SYSTEM_PERMISSION_CREATE.value,
                PermissionCode.SYSTEM_PERMISSION_UPDATE.value,
            )
        )
    ],
    response_model=Sequence[MenuOption],
)
def read_menu_options(session: SessionDep) -> Sequence[MenuOption]:
    """
    Read a flat menu list for selector controls.
    """
    return crud.get_menu_options(session=session)


@router.get(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_READ.value))],
    response_model=MenuTreePublic,
)
def read_menu(session: SessionDep, id: UUID) -> MenuTreePublic:
    """
    Read a menu by id.
    """
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    return MenuTreePublic.model_validate(menu)


@router.post(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_CREATE.value))],
    response_model=Message,
    status_code=201,
)
def create_menu(*, session: SessionDep, menu_in: MenuCreate) -> Message:
    """
    Create a menu.
    """
    menu_in = _normalize_create(menu_in)
    _validate_code(session=session, code=menu_in.code)
    _validate_parent(session=session, parent_id=menu_in.parent_id)
    _validate_visibility_permission(
        session=session, permission_id=menu_in.visibility_permission_id
    )
    _validate_item_type(
        menu_item_type=menu_in.menu_item_type,
        component=menu_in.component,
        url=menu_in.url,
    )
    crud.create_menu(session=session, menu_in=menu_in)
    return Message(message="Menu created successfully")


@router.put(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_UPDATE.value))],
    response_model=Message,
)
def update_menu(*, session: SessionDep, id: UUID, menu_in: MenuUpdate) -> Message:
    """
    Update a menu.
    """
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    _validate_code(session=session, code=menu_in.code, menu_id=id)
    _validate_parent(session=session, parent_id=menu_in.parent_id, menu_id=id)
    _validate_visibility_permission(
        session=session, permission_id=menu_in.visibility_permission_id
    )
    data = menu_in.model_dump(exclude_unset=True)
    effective_code = menu_in.code or menu.code
    effective_type = (
        menu_in.menu_item_type if "menu_item_type" in data else menu.menu_item_type
    )
    effective_component = menu_in.component if "component" in data else menu.component
    # 省略 component 的 tab 菜单，其 component 等于 code；改 code 时同步跟上
    if "code" in data and effective_component == menu.code:
        effective_component = effective_code
        data["component"] = effective_component
    effective_component = _default_tab_component(
        menu_item_type=effective_type,
        component=effective_component,
        code=effective_code,
    )
    # 即使默认值与现有值相同，显式提交 null 时也要回写，避免把 component 清空。
    if effective_component is not None and (
        effective_component != menu.component or "component" in data
    ):
        data["component"] = effective_component
    _validate_item_type(
        menu_item_type=effective_type,
        component=effective_component,
        url=menu_in.url if "url" in data else menu.url,
    )
    crud.update_menu(session=session, menu=menu, menu_in=MenuUpdate(**data))
    return Message(message="Menu updated successfully")


@router.delete(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_DELETE.value))],
    response_model=Message,
)
def delete_menu(session: SessionDep, id: UUID) -> Message:
    """
    Delete a menu. Children are lifted to the deleted menu's parent.
    """
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    crud.delete_menu(session=session, menu=menu)
    return Message(message="Menu deleted successfully")
