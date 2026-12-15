from collections.abc import Sequence

from sqlmodel import Session, col, func, select

from app.core.authorization import ALL_PERMISSIONS, get_user_permissions
from app.crud import permission as permission_crud
from app.crud.common import handle_search_params
from app.models.menu import (
    Menu,
    MenuCreate,
    MenuOption,
    MenuTreePublic,
    MenuTreesPublic,
    MenuUpdate,
    UserMenuTreePublic,
)
from app.models.permission import Permission
from app.models.user import User


def get_menu_by_code(*, session: Session, code: str) -> Menu | None:
    statement = select(Menu).where(col(Menu.code) == code)
    return session.exec(statement).first()


def get_menu_by_id(*, session: Session, id: int) -> Menu | None:
    return session.get(Menu, id)


def create_menu(*, session: Session, menu_in: MenuCreate) -> Menu:
    menu = Menu.model_validate(menu_in)
    session.add(menu)
    session.commit()
    session.refresh(menu)
    return menu


def update_menu(*, session: Session, menu: Menu, menu_in: MenuUpdate) -> Menu:
    menu.sqlmodel_update(menu_in.model_dump(exclude_unset=True))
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
            *handle_search_params(Menu, quick_search, ["title", "code"])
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
            id=menu.id or 0, code=menu.code, title=menu.title, parent_id=menu.parent_id
        )
        for menu in session.exec(statement).all()
    ]


def count_menus_linked_to_permission(*, session: Session, permission_id: int) -> int:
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
        permitted_ids: set[int] | None = None
    else:
        permitted_ids = {
            permission_id
            for permission_id in session.exec(
                select(Permission.id).where(col(Permission.code).in_(codes))
            ).all()
            if permission_id is not None
        }

    menus = session.exec(
        select(Menu).where(col(Menu.status).is_(True)).order_by(col(Menu.weight).desc())
    ).all()
    by_id = {menu.id: menu for menu in menus}

    def is_visible(menu: Menu) -> bool:
        if menu.visibility_permission_id is None:
            return True
        return permitted_ids is None or menu.visibility_permission_id in permitted_ids

    visible: set[int] = set()
    for menu in menus:
        if menu.id is None or not is_visible(menu):
            continue
        visible.add(menu.id)
        # 仅靠自身可见的节点会把自己的祖先链带出来
        parent_id = menu.parent_id
        while parent_id is not None and parent_id not in visible:
            parent = by_id.get(parent_id)
            if parent is None or not parent.status or parent.id is None:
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
