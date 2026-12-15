from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.models.permission import Permission
from tests.utils.utils import random_lower_string


def _permission_id(db: Session, code: str) -> int:
    permission = db.exec(select(Permission).where(Permission.code == code)).one()
    assert permission.id is not None
    return permission.id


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
    from tests.utils.menu import create_random_menu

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
    from tests.utils.user import authentication_token_from_username
    from tests.utils.utils import random_lower_string

    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string(),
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
    assert data["total"] == 1
    assert data["data"][0]["code"] == "system:user:read"
