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


def _validate_menu(
    *,
    session: SessionDep,
    menu_in: MenuCreate | MenuUpdate,
    menu_id: int | None = None,
) -> None:
    if menu_in.code:
        existing = crud.get_menu_by_code(session=session, code=menu_in.code)
        if existing and existing.id != menu_id:
            raise HTTPException(status_code=409, detail="Menu code already exists")

    if menu_in.parent_id is not None:
        parent = crud.get_menu_by_id(session=session, id=menu_in.parent_id)
        if parent is None:
            raise HTTPException(status_code=400, detail="Parent menu not found")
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

    if menu_in.visibility_permission_id is not None:
        permission = permission_crud.get_permission_by_id(
            session=session, id=menu_in.visibility_permission_id
        )
        if permission is None:
            raise HTTPException(
                status_code=400, detail="Visibility permission not found"
            )

    if menu_in.menu_item_type == MenuItemType.tab and not menu_in.component:
        raise HTTPException(status_code=400, detail="A tab menu requires a component")
    if menu_in.menu_item_type in (MenuItemType.iframe, MenuItemType.link):
        if not menu_in.url:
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
    """
    Read the menu tree.
    """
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
    """
    Read a flat menu list for selectors.
    """
    return crud.get_menu_options(session=session)


@router.get(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_READ.value))],
    response_model=MenuTreePublic,
)
def read_menu(session: SessionDep, id: int) -> MenuTreePublic:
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
    _validate_menu(session=session, menu_in=menu_in)
    crud.create_menu(session=session, menu_in=menu_in)
    return Message(message="Menu created successfully")


@router.put(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_UPDATE.value))],
    response_model=Message,
)
def update_menu(*, session: SessionDep, id: int, menu_in: MenuUpdate) -> Message:
    """
    Update a menu.
    """
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    _validate_menu(session=session, menu_in=menu_in, menu_id=id)
    crud.update_menu(session=session, menu=menu, menu_in=menu_in)
    return Message(message="Menu updated successfully")


@router.delete(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_MENU_DELETE.value))],
    response_model=Message,
)
def delete_menu(session: SessionDep, id: int) -> Message:
    """
    Delete a menu. Children are lifted to the deleted menu's parent.
    """
    menu = crud.get_menu_by_id(session=session, id=id)
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not found")
    crud.delete_menu(session=session, menu=menu)
    return Message(message="Menu deleted successfully")
