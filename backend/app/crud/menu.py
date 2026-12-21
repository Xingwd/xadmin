from collections.abc import Callable, Sequence
from uuid import UUID

from sqlmodel import Session, col, func, select

from app.core.authorization import get_user_permission_ids
from app.crud import permission as permission_crud
from app.crud.common import quick_search_clause
from app.models.menu import (
    Menu,
    MenuCreate,
    MenuOption,
    MenuTreePublic,
    MenuTreesPublic,
    MenuUpdate,
    UserMenuTreePublic,
)
from app.models.user import User


def _build_tree[NodeT](
    roots: Sequence[Menu],
    children_by_parent: dict[UUID | None, list[Menu]],
    *,
    to_node: Callable[[Menu, list[NodeT]], NodeT | None],
) -> list[NodeT]:
    """Recursively build a tree from grouped menus, guarding against cycles."""

    def build(menu: Menu, ancestors: frozenset[UUID]) -> NodeT | None:
        if menu.id in ancestors:
            return None
        child_ancestors = ancestors | {menu.id}
        children = [
            child_node
            for child in children_by_parent.get(menu.id, [])
            if (child_node := build(child, child_ancestors)) is not None
        ]
        return to_node(menu, children)

    return [node for root in roots if (node := build(root, frozenset())) is not None]


def get_menu_by_code(*, session: Session, code: str) -> Menu | None:
    statement = select(Menu).where(col(Menu.code) == code)
    return session.exec(statement).first()


def get_menu_by_id(*, session: Session, id: UUID) -> Menu | None:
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
    permission_crud.clear_menu_grouping(session=session, menu_id=menu.id)
    for child in session.exec(select(Menu).where(col(Menu.parent_id) == menu.id)).all():
        child.parent_id = menu.parent_id
        session.add(child)
    session.delete(menu)
    session.commit()


def get_menus(*, session: Session) -> Sequence[Menu]:
    return session.exec(select(Menu)).all()


def get_menu_trees(
    *,
    session: Session,
    quick_search: str | None = None,
    skip: int = 0,
    limit: int = 10,
) -> MenuTreesPublic:
    """Return one page of the menu tree for menu management.

    A quick search returns flat matches so a matching child is never hidden by
    an absent parent. Otherwise top-level trees are paginated and each tree is
    returned with its full subtree. ``count`` is the total number of top-level
    trees (or matching menus when searching).
    """
    statement = select(Menu).order_by(col(Menu.weight).desc(), col(Menu.code))
    statement = statement.where(
        *quick_search_clause([col(Menu.title), col(Menu.code)], quick_search)
    )
    menus = session.exec(statement).all()

    if quick_search:
        total = len(menus)
        page = menus[skip : skip + limit]
        return MenuTreesPublic(
            data=[MenuTreePublic(**menu.model_dump()) for menu in page],
            count=total,
        )

    children_by_parent: dict[UUID | None, list[Menu]] = {}
    for menu in menus:
        children_by_parent.setdefault(menu.parent_id, []).append(menu)

    roots = [menu for menu in menus if menu.parent_id is None]
    page_roots = roots[skip : skip + limit]
    return MenuTreesPublic(
        data=_build_tree(
            page_roots,
            children_by_parent,
            to_node=lambda menu, children: MenuTreePublic(
                **menu.model_dump(exclude={"children"}), children=children
            ),
        ),
        count=len(roots),
    )


def get_menu_options(*, session: Session) -> Sequence[MenuOption]:
    statement = select(Menu).order_by(col(Menu.weight).desc(), col(Menu.code))
    return [
        MenuOption(
            id=menu.id,
            code=menu.code,
            title=menu.title,
            parent_id=menu.parent_id,
        )
        for menu in session.exec(statement).all()
    ]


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

    def to_node(
        menu: Menu, children: list[UserMenuTreePublic]
    ) -> UserMenuTreePublic | None:
        # 目录没有可见子项时从结果中移除，避免出现空菜单组
        if menu.menu_item_type is None and not children:
            return None
        node = UserMenuTreePublic(**menu.model_dump(exclude={"children"}))
        node.children = children
        return node

    roots = [
        menu
        for menu in menus
        if menu.id in visible
        and not (menu.parent_id is not None and menu.parent_id in visible)
    ]
    return _build_tree(roots, children_by_parent, to_node=to_node)
