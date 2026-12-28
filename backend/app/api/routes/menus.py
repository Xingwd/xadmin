import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import SessionDep, require_any_permission, require_permission
from app.core.permissions import PermissionCode
from app.crud import menu as crud
from app.crud import permission as permission_crud
from app.models import Message
from app.models.menu import (
    Menu,
    MenuCreate,
    MenuItemType,
    MenuOption,
    MenuTreePublic,
    MenuTreesPublic,
    MenuUpdate,
)

router = APIRouter()


def _is_logical_component_name(value: str) -> bool:
    """A logical component name is a registry key, never a file path."""
    return (
        bool(value)
        and "/" not in value
        and "\\" not in value
        and not value.endswith(".vue")
    )


def _validate_menu(
    *,
    session: SessionDep,
    menu_in: MenuCreate | MenuUpdate,
    menu: Menu | None = None,
) -> None:
    data = menu_in.model_dump(exclude_unset=True)
    menu_id = menu.id if menu is not None else None

    code: str | None = data.get("code", menu.code if menu else None)
    parent_id: uuid.UUID | None = data.get(
        "parent_id", menu.parent_id if menu else None
    )
    menu_item_type: MenuItemType | None = data.get(
        "menu_item_type", menu.menu_item_type if menu else None
    )
    component: str | None = data.get("component", menu.component if menu else None)
    icon: str | None = data.get("icon", menu.icon if menu else None)
    url: str | None = data.get("url", menu.url if menu else None)
    visibility_permission_id: uuid.UUID | None = data.get(
        "visibility_permission_id",
        menu.visibility_permission_id if menu else None,
    )

    if code:
        existing = crud.get_menu_by_code(session=session, code=code)
        if existing and existing.id != menu_id:
            raise HTTPException(status_code=409, detail="Menu code already exists")

    if parent_id is not None:
        parent = crud.get_menu_by_id(session=session, id=parent_id)
        if parent is None:
            raise HTTPException(status_code=400, detail="Parent menu not found")
        if parent.menu_item_type is not None:
            raise HTTPException(
                status_code=400, detail="Parent menu must be a directory"
            )
        if menu_id is not None:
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

    if visibility_permission_id is not None:
        permission = permission_crud.get_permission_by_id(
            session=session, id=visibility_permission_id
        )
        if permission is None:
            raise HTTPException(
                status_code=400, detail="Visibility permission not found"
            )

    if icon and not icon.startswith("i-lucide-"):
        raise HTTPException(status_code=400, detail="Menu icon must use i-lucide-*")

    if menu_item_type == MenuItemType.tab:
        effective_component = component or code
        if not effective_component:
            raise HTTPException(
                status_code=400, detail="A tab menu requires a component"
            )
        if not _is_logical_component_name(effective_component):
            raise HTTPException(
                status_code=400,
                detail="Menu component must be a logical component name",
            )
    elif component and not _is_logical_component_name(component):
        raise HTTPException(
            status_code=400,
            detail="Menu component must be a logical component name",
        )
    if menu_item_type in (MenuItemType.iframe, MenuItemType.link) and not url:
        raise HTTPException(
            status_code=400, detail="An iframe/link menu requires a url"
        )


@router.get(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_READ.value))],
    response_model=MenuTreesPublic,
)
def read_menus(
    session: SessionDep,
    quick_search: str | None = Query(None, description="Quick search"),
) -> MenuTreesPublic:
    """Read the menu tree."""
    return crud.get_menu_trees(session=session, quick_search=quick_search)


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
    """Read a flat menu list for selector controls."""
    return crud.get_menu_options(session=session)


@router.get(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_READ.value))],
    response_model=MenuTreePublic,
)
def read_menu(session: SessionDep, id: uuid.UUID) -> MenuTreePublic:
    """Read a menu by id."""
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    return MenuTreePublic.model_validate(menu)


@router.post(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_CREATE.value))],
    response_model=MenuTreePublic,
    status_code=201,
)
def create_menu(*, session: SessionDep, menu_in: MenuCreate) -> MenuTreePublic:
    """Create a menu. Tab menus default their component to the menu code."""
    _validate_menu(session=session, menu_in=menu_in)
    menu = crud.create_menu(session=session, menu_in=menu_in)
    return MenuTreePublic.model_validate(menu)


@router.put(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_UPDATE.value))],
    response_model=MenuTreePublic,
)
def update_menu(
    *, session: SessionDep, id: uuid.UUID, menu_in: MenuUpdate
) -> MenuTreePublic:
    """Update a menu."""
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    _validate_menu(session=session, menu_in=menu_in, menu=menu)
    menu = crud.update_menu(session=session, menu=menu, menu_in=menu_in)
    return MenuTreePublic.model_validate(menu)


@router.delete(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_DELETE.value))],
    response_model=Message,
)
def delete_menu(session: SessionDep, id: uuid.UUID) -> Message:
    """Delete a menu. Children are lifted to the deleted menu's parent."""
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    crud.delete_menu(session=session, menu=menu)
    return Message(message="Menu deleted successfully")
