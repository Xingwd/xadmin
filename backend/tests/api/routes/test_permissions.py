import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, col, select

from app.core.config import settings
from app.core.permissions import SYSTEM_PERMISSIONS
from app.crud import menu as menu_crud
from app.crud import permission as permission_crud
from app.models.permission import Permission, PermissionOrigin
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import random_email, random_lower_string


def _permission(db: Session, code: str) -> Permission:
    permission = db.exec(select(Permission).where(Permission.code == code)).one()
    return permission


def test_system_permissions_synced_into_catalog(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"limit": 100},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    codes = {item["code"] for item in data["data"]}
    expected = {spec.code.value for spec in SYSTEM_PERMISSIONS}
    assert expected <= codes
    assert all(item["origin"] == "system" for item in data["data"])
    assert data["count"] >= len(expected)


def test_sync_system_permissions_is_idempotent(db: Session) -> None:
    permission = _permission(db, "system:user:read")
    original_title = permission.title
    permission.title = "管理员自定义标题"
    db.add(permission)
    db.commit()

    permission_crud.sync_system_permissions(session=db)
    permission_crud.sync_system_permissions(session=db)

    permissions = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).all()
    assert len(permissions) == 1
    assert permissions[0].title == "管理员自定义标题"

    permissions[0].title = original_title
    db.add(permissions[0])
    db.commit()


def test_create_ui_only_permission(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    r = client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": code, "title": "查看报表"},
    )
    assert r.status_code == 201
    assert r.json()["message"] == "Permission created successfully"


def test_create_permission_rejects_invalid_code(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": "not-a-code", "title": "Bad"},
    )
    assert r.status_code == 400


def test_create_permission_rejects_system_code(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": "system:user:read", "title": "Fake"},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Permission code belongs to a system permission"


def test_create_permission_rejects_duplicate(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    payload = {"code": code, "title": "A"}
    assert (
        client.post(
            f"{settings.API_V1_STR}/permissions/",
            headers=superuser_token_headers,
            json=payload,
        ).status_code
        == 201
    )
    r = client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json=payload,
    )
    assert r.status_code == 409


def test_update_permission_metadata(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": code, "title": "Old"},
    )
    permission = _permission(db, code)

    r = client.put(
        f"{settings.API_V1_STR}/permissions/{permission.id}",
        headers=superuser_token_headers,
        json={"title": "New", "description": "desc"},
    )
    assert r.status_code == 200
    db.expire_all()
    updated = db.get(Permission, permission.id)
    assert updated is not None
    assert updated.title == "New"
    assert updated.description == "desc"
    assert updated.code == code


def test_system_permission_code_cannot_be_renamed(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    permission = _permission(db, "system:user:read")
    original_title = permission.title
    try:
        r = client.put(
            f"{settings.API_V1_STR}/permissions/{permission.id}",
            headers=superuser_token_headers,
            json={"code": "system:user:renamed", "title": "Renamed"},
        )
        assert r.status_code == 200
        db.expire_all()
        updated = db.get(Permission, permission.id)
        assert updated is not None
        assert updated.code == "system:user:read"
        assert updated.title == "Renamed"
    finally:
        client.put(
            f"{settings.API_V1_STR}/permissions/{permission.id}",
            headers=superuser_token_headers,
            json={"title": original_title},
        )


def test_delete_ui_only_permission(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": code, "title": "Temp"},
    )
    permission = _permission(db, code)
    permission_id = permission.id

    r = client.delete(
        f"{settings.API_V1_STR}/permissions/{permission_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    db.expire_all()
    assert db.get(Permission, permission_id) is None


def test_delete_system_permission_is_rejected(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    permission = _permission(db, "system:user:read")
    r = client.delete(
        f"{settings.API_V1_STR}/permissions/{permission.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "System permissions cannot be deleted"


def test_read_permissions_requires_permission(client: TestClient, db: Session) -> None:
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/permissions/", headers=headers)
    assert r.status_code == 403


def test_read_permissions_quick_search(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"quick_search": "user:read"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 1
    assert data["data"][0]["code"] == "system:user:read"


def test_permission_options_accessible_to_role_manager(
    client: TestClient, db: Session
) -> None:
    headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:role:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/permissions/", headers=headers).status_code
        == 403
    )
    r = client.get(f"{settings.API_V1_STR}/permissions/options", headers=headers)
    assert r.status_code == 200
    assert any(item["code"] == "system:user:read" for item in r.json())


def _create_ui_only_permission(
    client: TestClient, headers: dict[str, str], **overrides: object
) -> str:
    code = str(overrides.pop("code", f"ui:{random_lower_string()[:10]}:view"))
    payload: dict[str, object] = {"code": code, "title": "UI-only 权限", **overrides}
    r = client.post(
        f"{settings.API_V1_STR}/permissions/", headers=headers, json=payload
    )
    assert r.status_code == 201
    return code


def _delete_ui_only_permission(
    client: TestClient, headers: dict[str, str], db: Session, code: str
) -> None:
    db.expire_all()
    permission = db.exec(select(Permission).where(Permission.code == code)).first()
    if permission is not None:
        client.delete(
            f"{settings.API_V1_STR}/permissions/{permission.id}", headers=headers
        )


def test_read_permissions_paginated_and_sorted(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    db.expire_all()
    total = len(
        db.exec(select(Permission).where(col(Permission.is_active).is_(True))).all()
    )

    first = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"skip": 0, "limit": 5, "order_by": "code", "order_direction": "asc"},
        headers=superuser_token_headers,
    )
    assert first.status_code == 200
    body = first.json()
    assert body["count"] == total
    first_codes = [item["code"] for item in body["data"]]
    assert len(first_codes) == 5
    assert first_codes == sorted(first_codes)

    second = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"skip": 5, "limit": 5, "order_by": "code", "order_direction": "asc"},
        headers=superuser_token_headers,
    )
    assert second.status_code == 200
    second_codes = [item["code"] for item in second.json()["data"]]
    assert len(second_codes) == 5
    assert second_codes == sorted(second_codes)
    assert set(first_codes).isdisjoint(second_codes)
    assert max(first_codes) <= min(second_codes)


def test_read_permissions_groups_by_menu_title(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    menu = menu_crud.get_menu_by_code(session=db, code="system.users")
    assert menu is not None
    ungrouped_code = _create_ui_only_permission(client, superuser_token_headers)
    grouped_code = _create_ui_only_permission(client, superuser_token_headers)
    try:
        db.expire_all()
        grouped = _permission(db, grouped_code)
        r = client.put(
            f"{settings.API_V1_STR}/permissions/{grouped.id}",
            headers=superuser_token_headers,
            json={"menu_id": str(menu.id)},
        )
        assert r.status_code == 200

        r = client.get(
            f"{settings.API_V1_STR}/permissions/",
            params={"quick_search": grouped_code},
            headers=superuser_token_headers,
        )
        item = r.json()["data"][0]
        assert item["code"] == grouped_code
        assert item["origin"] == "custom"
        assert item["menu_title"] == "用户管理"

        r = client.get(
            f"{settings.API_V1_STR}/permissions/",
            params={"quick_search": ungrouped_code},
            headers=superuser_token_headers,
        )
        item = r.json()["data"][0]
        assert item["origin"] == "custom"
        assert item["menu_title"] is None

        r = client.get(
            f"{settings.API_V1_STR}/permissions/",
            params={"quick_search": "system:user:read"},
            headers=superuser_token_headers,
        )
        system_item = r.json()["data"][0]
        assert system_item["origin"] == "system"
        assert system_item["menu_title"] == "用户管理"
    finally:
        _delete_ui_only_permission(client, superuser_token_headers, db, ungrouped_code)
        _delete_ui_only_permission(client, superuser_token_headers, db, grouped_code)


def test_system_permission_display_metadata_can_be_edited(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    permission = _permission(db, "system:user:read")
    original_title = permission.title
    original_description = permission.description
    try:
        r = client.put(
            f"{settings.API_V1_STR}/permissions/{permission.id}",
            headers=superuser_token_headers,
            json={"title": "查看用户（自定义）", "description": "新描述"},
        )
        assert r.status_code == 200
        db.expire_all()
        updated = db.get(Permission, permission.id)
        assert updated is not None
        assert updated.code == "system:user:read"
        assert updated.title == "查看用户（自定义）"
        assert updated.description == "新描述"
        assert updated.origin == PermissionOrigin.system
    finally:
        client.put(
            f"{settings.API_V1_STR}/permissions/{permission.id}",
            headers=superuser_token_headers,
            json={"title": original_title, "description": original_description},
        )


def test_create_permission_rejects_unknown_menu(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={
            "code": f"ui:{random_lower_string()[:10]}:view",
            "title": "Bad menu",
            "menu_id": str(uuid.uuid4()),
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Menu not found"


def test_update_permission_rejects_unknown_menu(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    permission = _permission(db, "system:user:read")
    r = client.put(
        f"{settings.API_V1_STR}/permissions/{permission.id}",
        headers=superuser_token_headers,
        json={"menu_id": str(uuid.uuid4())},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Menu not found"


def test_update_and_delete_permission_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    missing_id = uuid.uuid4()
    r = client.put(
        f"{settings.API_V1_STR}/permissions/{missing_id}",
        headers=superuser_token_headers,
        json={"title": "Missing"},
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Permission not found"
    r = client.delete(
        f"{settings.API_V1_STR}/permissions/{missing_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Permission not found"


def test_delete_ui_only_permission_referenced_by_menu_is_rejected(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = _create_ui_only_permission(client, superuser_token_headers)
    menu_code = random_lower_string()
    db.expire_all()
    permission = _permission(db, code)
    permission_id = permission.id
    menu_r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": menu_code,
            "title": "引用菜单",
            "visibility_permission_id": str(permission_id),
        },
    )
    assert menu_r.status_code == 201
    try:
        r = client.delete(
            f"{settings.API_V1_STR}/permissions/{permission_id}",
            headers=superuser_token_headers,
        )
        assert r.status_code == 409
        assert r.json()["detail"] == "Permission is still referenced by a menu"
        db.expire_all()
        assert db.get(Permission, permission_id) is not None

        menu = menu_crud.get_menu_by_code(session=db, code=menu_code)
        assert menu is not None
        assert (
            client.delete(
                f"{settings.API_V1_STR}/menus/{menu.id}",
                headers=superuser_token_headers,
            ).status_code
            == 200
        )
        r = client.delete(
            f"{settings.API_V1_STR}/permissions/{permission_id}",
            headers=superuser_token_headers,
        )
        assert r.status_code == 200
        db.expire_all()
        assert db.get(Permission, permission_id) is None
    finally:
        _delete_ui_only_permission(client, superuser_token_headers, db, code)


def test_permission_write_routes_require_permissions(
    client: TestClient, db: Session
) -> None:
    headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:permission:read"],
        db=db,
    )
    permission = _permission(db, "system:user:read")

    r = client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=headers,
        json={"code": f"ui:{random_lower_string()[:10]}:view", "title": "Denied"},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"

    r = client.put(
        f"{settings.API_V1_STR}/permissions/{permission.id}",
        headers=headers,
        json={"title": "Denied"},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"

    r = client.delete(
        f"{settings.API_V1_STR}/permissions/{permission.id}",
        headers=headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"
