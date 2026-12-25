from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.models import Permission
from tests.utils.menu import create_random_menu
from tests.utils.user import authentication_token_from_username
from tests.utils.utils import random_lower_string


def _permission_id(db: Session, code: str) -> str:
    permission = db.exec(select(Permission).where(Permission.code == code)).one()
    return str(permission.id)


def test_read_permission_catalog(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/permissions/", headers=superuser_token_headers
    )
    assert r.status_code == 200
    data = r.json()
    codes = [item["code"] for item in data["data"]]
    assert "system:user:read" in codes
    assert "system:permission:read" in codes
    assert data["count"] == len(data["data"])
    user_read = next(
        item for item in data["data"] if item["code"] == "system:user:read"
    )
    assert user_read["origin"] == "system"
    assert user_read["menu_title"] == "用户管理"


def test_create_custom_permission(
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
    create = {"code": code, "title": "A"}
    assert (
        client.post(
            f"{settings.API_V1_STR}/permissions/",
            headers=superuser_token_headers,
            json=create,
        ).status_code
        == 201
    )
    r = client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json=create,
    )
    assert r.status_code == 409


def test_update_custom_permission_metadata(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": code, "title": "Old"},
    )
    permission_id = _permission_id(db, code)

    r = client.put(
        f"{settings.API_V1_STR}/permissions/{permission_id}",
        headers=superuser_token_headers,
        json={"title": "New", "description": "desc"},
    )
    assert r.status_code == 200
    db.expire_all()
    permission = db.get(Permission, permission_id)
    assert permission is not None
    assert permission.title == "New"
    assert permission.description == "desc"


def test_update_system_permission_metadata_is_allowed(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    permission_id = _permission_id(db, "system:user:read")
    r = client.put(
        f"{settings.API_V1_STR}/permissions/{permission_id}",
        headers=superuser_token_headers,
        json={"title": "自定义标题"},
    )
    assert r.status_code == 200
    db.expire_all()
    permission = db.get(Permission, permission_id)
    assert permission is not None
    assert permission.title == "自定义标题"
    # restore the seeded title for other tests
    permission.title = "查看用户"
    db.add(permission)
    db.commit()


def test_delete_custom_permission(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": code, "title": "Temp"},
    )
    permission_id = _permission_id(db, code)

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
    permission_id = _permission_id(db, "system:user:read")
    r = client.delete(
        f"{settings.API_V1_STR}/permissions/{permission_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "System permissions cannot be deleted"


def test_delete_custom_permission_referenced_by_menu_is_rejected(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    client.post(
        f"{settings.API_V1_STR}/permissions/",
        headers=superuser_token_headers,
        json={"code": code, "title": "In use"},
    )
    permission_id = _permission_id(db, code)
    create_random_menu(db, visibility_permission_id=permission_id)

    r = client.delete(
        f"{settings.API_V1_STR}/permissions/{permission_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 409


def test_read_permissions_requires_permission(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/permissions/", headers=normal_user_token_headers
    )
    assert r.status_code == 403


def test_permission_options_accessible_to_role_manager(
    client: TestClient, db: Session
) -> None:
    """角色管理员需要权限目录来分配权限，不应被 system:permission:read 挡住。"""
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=["system:role:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/permissions/", headers=headers).status_code
        == 403
    )
    r = client.get(f"{settings.API_V1_STR}/permissions/options", headers=headers)
    assert r.status_code == 200
    options = r.json()
    assert any(item["code"] == "system:user:read" for item in options)
    user_read = next(item for item in options if item["code"] == "system:user:read")
    assert user_read["id"] == _permission_id(db, "system:user:read")
    assert user_read["title"] == "查看用户"
    assert user_read["menu_id"] is not None
    assert user_read["menu_title"] == "用户管理"
    assert user_read["origin"] == "system"


def test_read_permissions_quick_search(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"quick_search": "role:update"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    codes = [item["code"] for item in r.json()["data"]]
    assert codes == ["system:role:update"]


def test_read_permissions_paginates_and_sorts(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    prefix = random_lower_string()[:12]
    for index in range(3):
        r = client.post(
            f"{settings.API_V1_STR}/permissions/",
            headers=superuser_token_headers,
            json={"code": f"ui:{prefix}-{index}:view", "title": f"分页 {index}"},
        )
        assert r.status_code == 201

    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={
            "quick_search": prefix,
            "skip": 1,
            "limit": 2,
            "order_by": "code",
            "order_direction": "asc",
        },
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 3
    assert [item["code"] for item in data["data"]] == [
        f"ui:{prefix}-1:view",
        f"ui:{prefix}-2:view",
    ]


def test_read_permissions_filters_by_origin(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    prefix = random_lower_string()[:12]
    code = f"ui:{prefix}:view"
    assert (
        client.post(
            f"{settings.API_V1_STR}/permissions/",
            headers=superuser_token_headers,
            json={"code": code, "title": "来源筛选"},
        ).status_code
        == 201
    )

    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"origin": "custom", "quick_search": prefix},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert [item["code"] for item in r.json()["data"]] == [code]

    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"origin": "system", "quick_search": prefix},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["data"] == []


def test_read_permissions_includes_inactive_when_requested(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    code = f"ui:{prefix}:view"
    assert (
        client.post(
            f"{settings.API_V1_STR}/permissions/",
            headers=superuser_token_headers,
            json={"code": code, "title": "停用权限"},
        ).status_code
        == 201
    )
    permission = db.exec(select(Permission).where(Permission.code == code)).one()
    permission.is_active = False
    db.add(permission)
    db.commit()

    active = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"quick_search": prefix},
        headers=superuser_token_headers,
    )
    assert active.status_code == 200
    assert active.json()["data"] == []

    all_permissions = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"quick_search": prefix, "active_only": False},
        headers=superuser_token_headers,
    )
    assert all_permissions.status_code == 200
    items = all_permissions.json()["data"]
    assert [item["code"] for item in items] == [code]
    assert items[0]["is_active"] is False


def test_read_permissions_invalid_order_field(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/permissions/",
        params={"order_by": "not_a_column"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 400


def test_permission_mutations_require_matching_permission(
    client: TestClient, db: Session
) -> None:
    permission_id = _permission_id(db, "system:user:read")
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=["system:permission:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/permissions/", headers=headers).status_code
        == 200
    )
    assert (
        client.post(
            f"{settings.API_V1_STR}/permissions/",
            headers=headers,
            json={"code": "ui:denied:view", "title": "Denied"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{settings.API_V1_STR}/permissions/{permission_id}",
            headers=headers,
            json={"title": "Denied"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"{settings.API_V1_STR}/permissions/{permission_id}", headers=headers
        ).status_code
        == 403
    )


def test_system_permission_sync_is_idempotent_and_keeps_metadata(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    from app.core.db import _sync_permissions
    from app.models import PermissionOrigin

    permission_id = _permission_id(db, "system:user:read")
    r = client.put(
        f"{settings.API_V1_STR}/permissions/{permission_id}",
        headers=superuser_token_headers,
        json={"title": "自定义标题"},
    )
    assert r.status_code == 200

    _sync_permissions(db)
    db.expire_all()
    permission = db.get(Permission, permission_id)
    assert permission is not None
    assert permission.title == "自定义标题"
    assert permission.origin == PermissionOrigin.system
    assert permission.is_active is True

    # 同步是幂等的：系统权限数量不随重复同步增长
    from app.core.permissions import SYSTEM_PERMISSIONS

    system_count = len(
        db.exec(
            select(Permission).where(Permission.origin == PermissionOrigin.system)
        ).all()
    )
    assert system_count == len(SYSTEM_PERMISSIONS)
    # restore seeded title
    permission.title = "查看用户"
    db.add(permission)
    db.commit()
