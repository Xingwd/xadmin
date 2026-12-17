from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.core.permissions import SYSTEM_PERMISSIONS
from app.crud import permission as permission_crud
from app.models.permission import Permission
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


def test_delete_custom_permission(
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
