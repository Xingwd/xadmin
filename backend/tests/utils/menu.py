from collections.abc import Sequence

from sqlmodel import Session

from app.crud import menu as crud
from app.models.menu import Menu, MenuCreate, MenuItemType
from tests.utils.utils import random_lower_string


def create_random_menu(
    db: Session,
    *,
    title: str | None = None,
    code: str | None = None,
    parent_id: int | None = None,
    menu_item_type: MenuItemType | None = None,
    visibility_permission_id: int | None = None,
) -> Menu:
    menu_create = MenuCreate(
        title=title or random_lower_string(),
        code=code or random_lower_string(),
        parent_id=parent_id,
        menu_item_type=menu_item_type,
        component="/src/views/home.vue" if menu_item_type == MenuItemType.tab else None,
        url="https://example.com"
        if menu_item_type
        in (
            MenuItemType.iframe,
            MenuItemType.link,
        )
        else None,
        visibility_permission_id=visibility_permission_id,
    )
    return crud.create_menu(session=db, menu_in=menu_create)


def create_menu_tree(db: Session) -> Sequence[Menu]:
    root = create_random_menu(db)
    child = create_random_menu(db, parent_id=root.id)
    return [root, child]
