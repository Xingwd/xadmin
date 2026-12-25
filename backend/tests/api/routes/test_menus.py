from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.crud import menu as menu_crud
from app.models import MenuCreate, MenuItemType, Permission
from tests.utils.user import authentication_token_from_username
from tests.utils.utils import random_lower_string


def _menu_codes(nodes: list[dict[str, object]]) -> list[str]:
    return [str(node["code"]) for node in nodes]


def test_me_menus_hide_disabled_and_unpermitted_menus(
    client: TestClient, db: Session
) -> None:
    permission = db.exec(
        select(Permission).where(Permission.code == "system:role:read")
    ).one()
    directory = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Hidden Dir"),
    )
    visible = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Visible",
            parent_id=directory.id,
            menu_item_type=MenuItemType.tab,
            path="visible",
            component="visible",
        ),
    )
    disabled = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Disabled",
            menu_item_type=MenuItemType.tab,
            path="disabled",
            component="disabled",
            status=False,
        ),
    )
    hidden = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Needs Permission",
            menu_item_type=MenuItemType.tab,
            path="hidden",
            component="hidden",
            visibility_permission_id=permission.id,
        ),
    )

    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200
    roots = r.json()["menus"]
    root_codes = _menu_codes(roots)
    assert directory.code in root_codes
    assert disabled.code not in root_codes
    assert hidden.code not in root_codes

    directory_node = next(item for item in roots if item["code"] == directory.code)
    assert _menu_codes(directory_node["children"]) == [visible.code]


def test_me_menus_show_menu_when_permission_is_granted(
    client: TestClient, db: Session
) -> None:
    permission = db.exec(
        select(Permission).where(Permission.code == "system:role:read")
    ).one()
    menu = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Granted",
            menu_item_type=MenuItemType.tab,
            path="granted",
            component="granted",
            visibility_permission_id=permission.id,
        ),
    )
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=["system:role:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert menu.code in _menu_codes(r.json()["menus"])


def test_me_menus_drop_empty_directory(client: TestClient, db: Session) -> None:
    directory = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Empty Dir"),
    )
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert directory.code not in _menu_codes(r.json()["menus"])


def test_me_menus_show_parent_chain_for_visible_child(
    client: TestClient, db: Session
) -> None:
    parent = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Parent"),
    )
    child = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Child",
            parent_id=parent.id,
            menu_item_type=MenuItemType.tab,
            path="child",
            component="child",
        ),
    )
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    root = next(item for item in r.json()["menus"] if item["code"] == parent.code)
    assert _menu_codes(root["children"]) == [child.code]
