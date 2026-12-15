from sqlmodel import Session, select

from app.crud import menu as crud
from app.crud import permission as permission_crud
from app.models.menu import MenuItemType, MenuUpdate
from app.models.permission import PermissionOrigin
from tests.utils.menu import create_random_menu
from tests.utils.role import create_role_with_codes
from tests.utils.user import create_random_user
from tests.utils.utils import random_lower_string


def test_create_menu_and_tree(db: Session) -> None:
    root = create_random_menu(db)
    child = create_random_menu(db, parent_id=root.id)

    tree = crud.get_menu_trees(session=db, quick_search=root.code)
    assert len(tree.data) == 1
    assert tree.data[0].id == root.id

    full_tree = crud.get_menu_trees(session=db)
    node = next(item for item in full_tree.data if item.id == root.id)
    assert [item.id for item in node.children or []] == [child.id]


def test_update_menu_code(db: Session) -> None:
    menu = create_random_menu(db)
    new_code = random_lower_string()

    updated = crud.update_menu(session=db, menu=menu, menu_in=MenuUpdate(code=new_code))

    assert updated.code == new_code


def test_delete_menu_lifts_children(db: Session) -> None:
    root = create_random_menu(db)
    child = create_random_menu(db, parent_id=root.id)
    root_id = root.id

    crud.delete_menu(session=db, menu=root)

    db.refresh(child)
    assert child.parent_id is None
    db.expire_all()
    assert db.get(type(root), root_id) is None


def test_user_menus_filtered_by_permission(db: Session) -> None:
    permission = permission_crud.get_permission_by_code(
        session=db, code="system:user:read"
    )
    assert permission is not None and permission.id is not None

    parent = create_random_menu(db)
    allowed = create_random_menu(
        db,
        parent_id=parent.id,
        menu_item_type=MenuItemType.tab,
        visibility_permission_id=permission.id,
    )
    create_random_menu(db)  # 无可见性限制，对所有人可见

    user = create_random_user(db)

    def flatten(items) -> list[str]:
        result: list[str] = []
        for item in items:
            result.append(item.code)
            result.extend(flatten(item.children or []))
        return result

    codes = flatten(crud.get_user_menus(session=db, user=user))
    # 未授权时受限菜单不可见，父目录也不会因为空目录而出现
    assert allowed.code not in codes
    assert parent.code not in codes

    role = create_role_with_codes(db, ["system:user:read"])
    from app.crud import role as role_crud

    assert role.id is not None
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])
    db.refresh(user)

    codes = flatten(crud.get_user_menus(session=db, user=user))
    assert allowed.code in codes
    # 父目录因为子项可见而被带出
    assert parent.code in codes


def test_user_menus_hides_empty_directories(db: Session) -> None:
    parent = create_random_menu(db)
    permission = permission_crud.get_permission_by_code(
        session=db, code="system:role:read"
    )
    assert permission is not None and permission.id is not None
    create_random_menu(
        db,
        parent_id=parent.id,
        menu_item_type=MenuItemType.tab,
        visibility_permission_id=permission.id,
    )

    user = create_random_user(db)
    codes = [menu.code for menu in crud.get_user_menus(session=db, user=user)]
    assert parent.code not in codes


def test_user_menus_iframe_with_custom_visibility(db: Session) -> None:
    custom = permission_crud.create_custom_permission(
        session=db,
        code="ui:report:view",
        title="查看报表",
        description=None,
        menu_id=None,
    )
    assert custom.id is not None

    link = create_random_menu(
        db,
        menu_item_type=MenuItemType.link,
        visibility_permission_id=custom.id,
    )
    user = create_random_user(db)

    codes = [menu.code for menu in crud.get_user_menus(session=db, user=user)]
    assert link.code not in codes

    role = create_role_with_codes(db, ["ui:report:view"])
    from app.crud import role as role_crud

    assert role.id is not None
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])
    db.refresh(user)

    codes = [menu.code for menu in crud.get_user_menus(session=db, user=user)]
    assert link.code in codes


def test_sync_system_permissions_is_idempotent(db: Session) -> None:
    from app.models.permission import Permission

    count_before = len(
        db.exec(
            select(Permission).where(Permission.origin == PermissionOrigin.system)
        ).all()
    )
    permission_crud.sync_system_permissions(session=db)
    permission_crud.sync_system_permissions(session=db)
    count_after = len(
        db.exec(
            select(Permission).where(Permission.origin == PermissionOrigin.system)
        ).all()
    )
    assert count_after == count_before
