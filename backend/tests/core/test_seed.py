import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.core.db import clear_db, init_db, reset_db
from app.core.permissions import SYSTEM_PERMISSIONS
from app.models.menu import Menu
from app.models.permission import Permission
from app.models.user import User
from tests.utils.utils import (
    get_superuser_token_headers,
    random_email,
    random_lower_string,
)

# 种子菜单的期望值来自决策 #40 的迁移对照表（旧种子 → lucide 图标 + 逻辑组件名）。
EXPECTED_SEED_MENUS: dict[str, dict[str, object]] = {
    "home": {
        "title": "主页",
        "parent": None,
        "menu_item_type": "tab",
        "path": "home",
        "icon": "i-lucide-house",
        "component": "home",
        "weight": 999,
        "visibility_permission": None,
    },
    "routine": {
        "title": "常规管理",
        "parent": None,
        "menu_item_type": None,
        "path": "routine",
        "icon": "i-lucide-settings",
        "component": None,
        "weight": 2,
        "visibility_permission": None,
    },
    "routine.user-info": {
        "title": "个人信息",
        "parent": "routine",
        "menu_item_type": "tab",
        "path": "routine/user-info",
        "icon": "i-lucide-user-round",
        "component": "routine.user-info",
        "weight": 1,
        "visibility_permission": None,
    },
    "system": {
        "title": "系统管理",
        "parent": None,
        "menu_item_type": None,
        "path": "system",
        "icon": "i-lucide-cog",
        "component": None,
        "weight": 1,
        "visibility_permission": None,
    },
    "system.menus": {
        "title": "菜单管理",
        "parent": "system",
        "menu_item_type": "tab",
        "path": "system/menus",
        "icon": "i-lucide-layout-grid",
        "component": "system.menus",
        "weight": 100,
        "visibility_permission": "system:menu:read",
    },
    "system.permissions": {
        "title": "权限管理",
        "parent": "system",
        "menu_item_type": "tab",
        "path": "system/permissions",
        "icon": "i-lucide-lock",
        "component": "system.permissions",
        "weight": 99,
        "visibility_permission": "system:permission:read",
    },
    "system.roles": {
        "title": "角色管理",
        "parent": "system",
        "menu_item_type": "tab",
        "path": "system/roles",
        "icon": "i-lucide-users",
        "component": "system.roles",
        "weight": 98,
        "visibility_permission": "system:role:read",
    },
    "system.users": {
        "title": "用户管理",
        "parent": "system",
        "menu_item_type": "tab",
        "path": "system/users",
        "icon": "i-lucide-user-cog",
        "component": "system.users",
        "weight": 97,
        "visibility_permission": "system:user:read",
    },
    "system.operation-logs": {
        "title": "操作日志",
        "parent": "system",
        "menu_item_type": "tab",
        "path": "system/operation-logs",
        "icon": "i-lucide-scroll-text",
        "component": "system.operation-logs",
        "weight": 96,
        "visibility_permission": "system:operation-log:read",
    },
}


def _flatten_menus(nodes: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    flattened: dict[str, dict[str, object]] = {}
    for node in nodes:
        flattened[str(node["code"])] = node
        children = node.get("children")
        if isinstance(children, list):
            flattened.update(_flatten_menus(children))
    return flattened


def _fetch_menu_tree(
    client: TestClient, headers: dict[str, str]
) -> dict[str, dict[str, object]]:
    r = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"limit": 100},
        headers=headers,
    )
    assert r.status_code == 200
    return _flatten_menus(r.json()["data"])


def _fetch_permissions(
    client: TestClient, headers: dict[str, str]
) -> dict[str, dict[str, object]]:
    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"limit": 100},
        headers=headers,
    )
    assert r.status_code == 200
    return {item["code"]: item for item in r.json()["data"]}


def test_init_db_seeds_empty_database_through_public_api(
    client: TestClient, db: Session
) -> None:
    clear_db(db)
    init_db(db)

    headers = get_superuser_token_headers(client)

    me = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["is_superuser"] is True
    assert me.json()["permissions"] == ["*"]

    menus = _fetch_menu_tree(client, headers)
    assert set(menus) == set(EXPECTED_SEED_MENUS)
    permissions = _fetch_permissions(client, headers)
    for code, expected in EXPECTED_SEED_MENUS.items():
        node = menus[code]
        assert node["title"] == expected["title"]
        assert node["menu_item_type"] == expected["menu_item_type"]
        assert node["path"] == expected["path"]
        assert node["icon"] == expected["icon"]
        assert node["component"] == expected["component"]
        assert node["weight"] == expected["weight"]
        visibility = expected["visibility_permission"]
        if visibility is None:
            assert node["visibility_permission_id"] is None
        else:
            assert (
                node["visibility_permission_id"] == permissions[str(visibility)]["id"]
            )

    system_node = menus["system"]
    system_children = system_node["children"]
    assert isinstance(system_children, list)
    assert {child["code"] for child in system_children} == {
        code for code in EXPECTED_SEED_MENUS if code.startswith("system.")
    }

    assert len(permissions) == len(SYSTEM_PERMISSIONS)
    assert set(permissions) == {spec.code.value for spec in SYSTEM_PERMISSIONS}
    assert all(item["origin"] == "system" for item in permissions.values())


def test_init_db_is_idempotent(client: TestClient, db: Session) -> None:
    reset_db(db)
    headers = get_superuser_token_headers(client)
    first_menus = _fetch_menu_tree(client, headers)

    init_db(db)
    init_db(db)

    second_menus = _fetch_menu_tree(client, headers)
    assert set(second_menus) == set(EXPECTED_SEED_MENUS)
    assert {code: node["id"] for code, node in second_menus.items()} == {
        code: node["id"] for code, node in first_menus.items()
    }

    db.expire_all()
    assert len(db.exec(select(Menu)).all()) == len(EXPECTED_SEED_MENUS)
    assert len(db.exec(select(Permission)).all()) == len(SYSTEM_PERMISSIONS)
    assert len(db.exec(select(User)).all()) == 1


def test_init_db_keeps_admin_menu_edits(client: TestClient, db: Session) -> None:
    reset_db(db)
    headers = get_superuser_token_headers(client)
    menus = _fetch_menu_tree(client, headers)
    users_menu_id = menus["system.users"]["id"]

    r = client.put(
        f"{settings.API_V1_STR}/menus/{users_menu_id}",
        headers=headers,
        json={
            "title": "管理员改过的用户管理",
            "weight": 7,
            "icon": "i-lucide-user",
            "visibility_permission_id": None,
        },
    )
    assert r.status_code == 200

    init_db(db)

    updated = _fetch_menu_tree(client, headers)["system.users"]
    assert updated["title"] == "管理员改过的用户管理"
    assert updated["weight"] == 7
    assert updated["icon"] == "i-lucide-user"
    assert updated["visibility_permission_id"] is None
    assert len(_fetch_menu_tree(client, headers)) == len(EXPECTED_SEED_MENUS)


def test_reset_db_restores_seed_baseline(client: TestClient, db: Session) -> None:
    reset_db(db)
    headers = get_superuser_token_headers(client)
    menus = _fetch_menu_tree(client, headers)

    assert (
        client.put(
            f"{settings.API_V1_STR}/menus/{menus['system.users']['id']}",
            headers=headers,
            json={"title": "临时改名"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=headers,
            json={"code": random_lower_string()[:20], "title": "临时菜单"},
        ).status_code
        == 201
    )
    extra_email = random_email()
    assert (
        client.post(
            f"{settings.API_V1_STR}/private/users/",
            json={
                "email": extra_email,
                "password": random_lower_string(),
                "full_name": "临时用户",
            },
        ).status_code
        == 200
    )

    reset_db(db)

    restored_headers = get_superuser_token_headers(client)
    restored_menus = _fetch_menu_tree(client, restored_headers)
    assert set(restored_menus) == set(EXPECTED_SEED_MENUS)
    assert restored_menus["system.users"]["title"] == "用户管理"
    db.expire_all()
    assert db.exec(select(User).where(User.email == extra_email)).first() is None
    assert [user.email for user in db.exec(select(User)).all()] == [
        settings.FIRST_SUPERUSER
    ]


def test_initial_data_cli_reset_restores_seed(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import initial_data

    reset_db(db)
    headers = get_superuser_token_headers(client)
    menus = _fetch_menu_tree(client, headers)
    assert (
        client.put(
            f"{settings.API_V1_STR}/menus/{menus['system.users']['id']}",
            headers=headers,
            json={"title": "临时改名"},
        ).status_code
        == 200
    )
    extra_email = random_email()
    assert (
        client.post(
            f"{settings.API_V1_STR}/private/users/",
            json={
                "email": extra_email,
                "password": random_lower_string(),
                "full_name": "临时用户",
            },
        ).status_code
        == 200
    )

    monkeypatch.setattr("sys.argv", ["initial_data.py", "--reset"])
    initial_data.main()

    restored_headers = get_superuser_token_headers(client)
    restored_menus = _fetch_menu_tree(client, restored_headers)
    assert set(restored_menus) == set(EXPECTED_SEED_MENUS)
    assert restored_menus["system.users"]["title"] == "用户管理"
    db.expire_all()
    assert db.exec(select(User).where(User.email == extra_email)).first() is None


def test_initial_data_cli_seeds_without_reset(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import initial_data

    reset_db(db)
    monkeypatch.setattr("sys.argv", ["initial_data.py"])
    initial_data.main()

    headers = get_superuser_token_headers(client)
    assert set(_fetch_menu_tree(client, headers)) == set(EXPECTED_SEED_MENUS)
