from uuid import UUID

from sqlmodel import Session, select

from app.models.menu import Menu, MenuItemType
from tests.utils.utils import random_lower_string


def create_menus(db: Session) -> list[Menu]:
    """Create the minimal menu tree used when /users/me menus are asserted."""
    root = db.exec(select(Menu).where(Menu.code == "system")).first()
    if root is None:
        root = Menu.model_validate({"code": "system", "title": "系统管理", "weight": 1})
        db.add(root)
        db.flush()
    child = db.exec(select(Menu).where(Menu.code == "system.users")).first()
    if child is None:
        child = Menu.model_validate(
            {
                "code": "system.users",
                "title": "用户管理",
                "parent_id": root.id,
                "menu_item_type": MenuItemType.tab,
                "component": "system.users",
                "path": "system/users",
                "weight": 100,
            }
        )
        db.add(child)
    db.commit()
    db.refresh(root)
    db.refresh(child)
    return [root, child]


def create_random_menu(
    db: Session,
    *,
    code: str | None = None,
    title: str = "随机菜单",
    menu_item_type: MenuItemType | None = MenuItemType.tab,
    component: str | None = None,
    parent_id: UUID | None = None,
    url: str | None = None,
    visibility_permission_id: UUID | None = None,
    weight: int = 0,
    status: bool = True,
    icon: str | None = None,
    path: str | None = None,
) -> Menu:
    code = code or random_lower_string()
    if menu_item_type == MenuItemType.tab and component is None:
        component = code
    if menu_item_type in (MenuItemType.iframe, MenuItemType.link) and url is None:
        url = "https://example.com"
    menu = Menu.model_validate(
        {
            "code": code,
            "title": title,
            "menu_item_type": menu_item_type,
            "component": component,
            "parent_id": parent_id,
            "url": url,
            "path": path if path is not None else code,
            "visibility_permission_id": visibility_permission_id,
            "weight": weight,
            "status": status,
            "icon": icon,
        }
    )
    db.add(menu)
    db.commit()
    db.refresh(menu)
    return menu
