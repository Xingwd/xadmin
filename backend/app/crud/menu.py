from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, func, select

from app.core.authorization import get_user_permission_ids
from app.models.menu import Menu, UserMenuTreePublic
from app.models.user import User


def get_menu_by_code(*, session: Session, code: str) -> Menu | None:
    statement = select(Menu).where(col(Menu.code) == code)
    return session.exec(statement).first()


def get_menu_by_id(*, session: Session, id: UUID) -> Menu | None:
    return session.get(Menu, id)


def get_menus(*, session: Session) -> Sequence[Menu]:
    return session.exec(select(Menu)).all()


def count_menus_linked_to_permission(*, session: Session, permission_id: UUID) -> int:
    return session.exec(
        select(func.count())
        .select_from(Menu)
        .where(col(Menu.visibility_permission_id) == permission_id)
    ).one()


def get_user_menus(*, session: Session, user: User) -> list[UserMenuTreePublic]:
    """Return the menu tree a user is allowed to see.

    A menu is visible when it is enabled and its ``visibility_permission_id``
    is empty or held by the user. The parent chain of a visible menu stays
    visible so the tree remains navigable. Permission resolution is delegated
    to ``core.authorization`` so the superuser bypass stays in one place.
    """
    permitted_ids = get_user_permission_ids(session=session, user=user)

    menus = session.exec(
        select(Menu).where(col(Menu.status).is_(True)).order_by(col(Menu.weight).desc())
    ).all()
    by_id = {menu.id: menu for menu in menus}

    def is_visible(menu: Menu) -> bool:
        if menu.visibility_permission_id is None:
            return True
        return permitted_ids is None or menu.visibility_permission_id in permitted_ids

    visible: set[UUID] = set()
    for menu in menus:
        if not is_visible(menu):
            continue
        visible.add(menu.id)
        parent_id = menu.parent_id
        while parent_id is not None and parent_id not in visible:
            parent = by_id.get(parent_id)
            if parent is None or not parent.status:
                break
            visible.add(parent.id)
            parent_id = parent.parent_id

    children_by_parent: dict[UUID | None, list[Menu]] = {}
    for menu in menus:
        if menu.id in visible:
            children_by_parent.setdefault(menu.parent_id, []).append(menu)

    def build(
        menu: Menu, ancestors: frozenset[UUID] = frozenset()
    ) -> UserMenuTreePublic | None:
        if menu.id in ancestors:
            return None
        child_ancestors = ancestors | {menu.id}
        children = [
            child_node
            for child in children_by_parent.get(menu.id, [])
            if (child_node := build(child, child_ancestors)) is not None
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
