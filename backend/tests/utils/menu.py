from sqlmodel import Session, select

from app.models.menu import Menu, MenuItemType


def create_menus(db: Session) -> list[Menu]:
    """Create the minimal menu tree used when /users/me menus are asserted."""
    root = db.exec(select(Menu).where(Menu.code == "system")).first()
    if root is None:
        root = Menu(code="system", title="系统管理", weight=1)
        db.add(root)
        db.flush()
    child = db.exec(select(Menu).where(Menu.code == "system.users")).first()
    if child is None:
        child = Menu(
            code="system.users",
            title="用户管理",
            parent_id=root.id,
            menu_item_type=MenuItemType.tab,
            component="system.users",
            path="system/users",
            weight=100,
        )
        db.add(child)
    db.commit()
    db.refresh(root)
    db.refresh(child)
    return [root, child]


def create_random_menu(
    db: Session,
    *,
    code: str,
    title: str = "随机菜单",
    visibility_permission_id=None,
) -> Menu:
    menu = Menu(
        code=code,
        title=title,
        menu_item_type=MenuItemType.tab,
        component=code,
        path=code,
        visibility_permission_id=visibility_permission_id,
    )
    db.add(menu)
    db.commit()
    db.refresh(menu)
    return menu
