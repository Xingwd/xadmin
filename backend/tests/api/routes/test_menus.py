from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from tests.utils.menu import create_random_menu
from tests.utils.utils import random_lower_string


def test_create_menu(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": random_lower_string(),
            "title": "报表",
            "menu_item_type": "tab",
            "path": "reports",
            "component": "/src/views/home.vue",
        },
    )
    assert r.status_code == 201
    assert r.json()["message"] == "Menu created successfully"


def test_create_menu_tab_requires_component(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": random_lower_string(),
            "title": "Bad",
            "menu_item_type": "tab",
            "path": "bad",
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "A tab menu requires a component"


def test_create_menu_link_requires_url(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": random_lower_string(),
            "title": "External",
            "menu_item_type": "link",
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "An iframe/link menu requires a url"


def test_create_menu_duplicate_code(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    menu = create_random_menu(db)
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={"code": menu.code, "title": "Duplicate"},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Menu code already exists"


def test_read_menu_tree(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/menus/", headers=superuser_token_headers)
    assert r.status_code == 200
    codes = [item["code"] for item in r.json()["data"]]
    assert "system" in codes


def test_read_menu_options(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/menus/options", headers=superuser_token_headers
    )
    assert r.status_code == 200
    assert any(item["code"] == "system.users" for item in r.json())


def test_update_menu(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    menu = create_random_menu(db)
    r = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={"title": "Renamed"},
    )
    assert r.status_code == 200
    db.refresh(menu)
    assert menu.title == "Renamed"


def test_delete_menu(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    menu = create_random_menu(db)
    menu_id = menu.id
    r = client.delete(
        f"{settings.API_V1_STR}/menus/{menu_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    db.expire_all()
    assert db.get(type(menu), menu_id) is None


def test_read_menus_requires_permission(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/menus/", headers=normal_user_token_headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_menu_visibility_permission_must_exist(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": random_lower_string(),
            "title": "Temp",
            "visibility_permission_id": 999999,
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Visibility permission not found"


def test_menu_options_accessible_to_permission_manager(
    client: TestClient, db: Session
) -> None:
    """权限管理员配置菜单分组时需要菜单选项。"""
    from tests.utils.user import authentication_token_from_username
    from tests.utils.utils import random_lower_string

    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string(),
        permission_codes=["system:permission:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/menus/", headers=headers).status_code == 403
    )
    r = client.get(f"{settings.API_V1_STR}/menus/options", headers=headers)
    assert r.status_code == 200
    assert any(item["code"] == "system.users" for item in r.json())
