import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlmodel import Session, col, func, select

from app.core.authorization import ALL_PERMISSIONS, get_user_permissions
from app.crud import permission as permission_crud
from app.crud.common import handle_quick_search
from app.models import (
    Menu,
    MenuCreate,
    MenuItemType,
    MenuOption,
    MenuTreePublic,
    MenuTreesPublic,
    MenuUpdate,
    Permission,
    User,
    UserMenuTreePublic,
)


def get_menu_by_code(*, session: Session, code: str) -> Menu | None:
    statement = select(Menu).where(col(Menu.code) == code)
    return session.exec(statement).first()


def get_menu_by_id(*, session: Session, id: uuid.UUID) -> Menu | None:
    return session.get(Menu, id)


def create_menu(*, session: Session, menu_in: MenuCreate) -> Menu:
    data = menu_in.model_dump()
    if data.get("menu_item_type") == MenuItemType.tab and not data.get("component"):
        data["component"] = data["code"]
    menu = Menu.model_validate(data)
    session.add(menu)
    session.commit()
    session.refresh(menu)
    return menu


def update_menu(*, session: Session, menu: Menu, menu_in: MenuUpdate) -> Menu:
    data = menu_in.model_dump(exclude_unset=True)
    effective_type = data.get("menu_item_type", menu.menu_item_type)
    effective_code = data.get("code", menu.code)
    if effective_type == MenuItemType.tab:
        # 逻辑组件名默认等于 code：改 code 而未显式指定 component 时保持同步
        if "component" in data:
            if not data["component"]:
                data["component"] = effective_code
        elif effective_code and menu.component in (None, "", menu.code):
            data["component"] = effective_code
    elif "component" not in data:
        # iframe/link/目录不需要组件，切换类型时清掉旧值
        data["component"] = None
    menu.sqlmodel_update(data)
    menu.updated_at = datetime.now(UTC)
    session.add(menu)
    session.commit()
    session.refresh(menu)
    return menu


def delete_menu(*, session: Session, menu: Menu) -> None:
    """Delete a menu, lifting its children to the deleted menu's parent."""
    # 权限的 menu_id 只是展示分组，菜单删除后需要断开引用
    if menu.id is not None:
        permission_crud.clear_menu_grouping(session=session, menu_id=menu.id)
    for child in session.exec(select(Menu).where(col(Menu.parent_id) == menu.id)).all():
        child.parent_id = menu.parent_id
        session.add(child)
    session.delete(menu)
    session.commit()


def get_menus(*, session: Session) -> Sequence[Menu]:
    return session.exec(select(Menu)).all()


def get_menu_trees(
    *, session: Session, quick_search: str | None = None
) -> MenuTreesPublic:
    statement = select(Menu).order_by(col(Menu.weight).desc())
    if quick_search:
        statement = statement.where(
            *handle_quick_search(Menu, quick_search, ["title", "code"])
        )
    menus = session.exec(statement).all()

    if quick_search:
        # 搜索结果扁平返回，避免父节点缺席导致结果为空
        return MenuTreesPublic(
            data=[
                MenuTreePublic(**menu.model_dump(exclude={"children"}))
                for menu in menus
            ]
        )

    return MenuTreesPublic(
        data=[
            MenuTreePublic.model_validate(menu, update={"children": menu.children})
            for menu in menus
            if menu.parent_id is None
        ]
    )


def get_menu_options(*, session: Session) -> Sequence[MenuOption]:
    statement = select(Menu).order_by(col(Menu.weight).desc(), col(Menu.id))
    return [
        MenuOption(
            id=menu.id, code=menu.code, title=menu.title, parent_id=menu.parent_id
        )
        for menu in session.exec(statement).all()
    ]


def count_menus_linked_to_permission(
    *, session: Session, permission_id: uuid.UUID
) -> int:
    return session.exec(
        select(func.count())
        .select_from(Menu)
        .where(col(Menu.visibility_permission_id) == permission_id)
    ).one()


def get_user_menus(*, session: Session, user: User) -> Sequence[UserMenuTreePublic]:
    """Return the menu tree a user is allowed to see.

    A menu is visible when it is enabled and its ``visibility_permission_id``
    is empty or held by the user. The parent chain of a visible menu stays
    visible so the tree remains navigable.
    """
    codes = get_user_permissions(session=session, user=user)
    if ALL_PERMISSIONS in codes:
        permitted_ids: set[uuid.UUID] | None = None
    else:
        permitted_ids = set(
            session.exec(
                select(Permission.id).where(col(Permission.code).in_(codes))
            ).all()
        )

    menus = session.exec(
        select(Menu).where(col(Menu.status).is_(True)).order_by(col(Menu.weight).desc())
    ).all()
    by_id = {menu.id: menu for menu in menus}

    def is_visible(menu: Menu) -> bool:
        if menu.visibility_permission_id is None:
            return True
        return permitted_ids is None or menu.visibility_permission_id in permitted_ids

    visible: set[uuid.UUID] = set()
    for menu in menus:
        if not is_visible(menu):
            continue
        visible.add(menu.id)
        # 仅靠自身可见的节点会把自己的祖先链带出来
        parent_id = menu.parent_id
        while parent_id is not None and parent_id not in visible:
            parent = by_id.get(parent_id)
            if parent is None or not parent.status:
                break
            visible.add(parent.id)
            parent_id = parent.parent_id

    def build(menu: Menu) -> UserMenuTreePublic | None:
        children = [
            child_node
            for child in menu.children
            if child.id in visible
            if (child_node := build(child)) is not None
        ]
        # 目录没有可见子项时从结果中移除，避免出现空菜单组
        if menu.menu_item_type is None and not children:
            return None
        node = UserMenuTreePublic(**menu.model_dump(exclude={"children"}))
        node.children = children
        return node

    roots: list[UserMenuTreePublic] = []
    for menu in menus:
        if menu.id not in visible:
            continue
        if menu.parent_id is not None and menu.parent_id in visible:
            continue
        node = build(menu)
        if node is not None:
            roots.append(node)
    return roots
