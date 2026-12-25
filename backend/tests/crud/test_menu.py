from sqlmodel import Session, select

from app.crud import menu as crud
from app.models import Menu, MenuCreate, MenuItemType, MenuUpdate, Permission
from tests.utils.utils import random_lower_string


def _permission(db: Session, code: str) -> Permission:
    return db.exec(select(Permission).where(Permission.code == code)).one()


def test_create_and_read_menu(db: Session) -> None:
    menu = crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="报表",
            menu_item_type=MenuItemType.tab,
            path="reports",
            component="reports",
        ),
    )
    assert crud.get_menu_by_id(session=db, id=menu.id) is not None
    assert crud.get_menu_by_code(session=db, code=menu.code) is not None
    assert menu in crud.get_menus(session=db)


def test_update_menu(db: Session) -> None:
    menu = crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Old"),
    )
    updated = crud.update_menu(
        session=db,
        menu=menu,
        menu_in=MenuUpdate(title="New"),
    )
    assert updated.title == "New"


def test_delete_menu_lifts_children_and_clears_grouping(db: Session) -> None:
    parent = crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Parent"),
    )
    child = crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(), title="Child", parent_id=parent.id
        ),
    )
    permission = _permission(db, "system:role:read")
    permission.menu_id = parent.id
    db.add(permission)
    db.commit()

    crud.delete_menu(session=db, menu=parent)
    db.expire_all()
    assert db.get(Menu, parent.id) is None
    refreshed_child = db.get(Menu, child.id)
    assert refreshed_child is not None
    assert refreshed_child.parent_id is None
    assert db.get(Permission, permission.id).menu_id is None


def test_get_menu_trees_and_options(db: Session) -> None:
    parent = crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Tree Parent"),
    )
    child = crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(), title="Tree Child", parent_id=parent.id
        ),
    )
    trees = crud.get_menu_trees(session=db)
    root = next(item for item in trees.data if item.id == parent.id)
    assert root.children is not None
    assert any(item.id == child.id for item in root.children)

    flat = crud.get_menu_trees(session=db, quick_search="Tree Child")
    assert any(item.id == child.id for item in flat.data)

    options = crud.get_menu_options(session=db)
    assert any(item.id == child.id for item in options)


def test_count_menus_linked_to_permission(db: Session) -> None:
    permission = _permission(db, "system:menu:read")
    before = crud.count_menus_linked_to_permission(
        session=db, permission_id=permission.id
    )
    menu = crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Linked",
            visibility_permission_id=permission.id,
        ),
    )
    after = crud.count_menus_linked_to_permission(
        session=db, permission_id=permission.id
    )
    assert after == before + 1
    crud.delete_menu(session=db, menu=menu)
