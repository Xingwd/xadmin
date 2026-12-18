import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import crud
from app.core.config import settings
from app.models.permission import Permission
from tests.utils.role import create_random_role
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import random_email, random_lower_string


def test_create_role(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    data = {"name": "Foo", "code": random_lower_string()}
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 201
    assert r.json()["code"] == data["code"]


def test_create_role_code_required(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=superuser_token_headers,
        json={"name": random_lower_string()},
    )
    assert r.status_code == 422


def test_create_role_name_already_exists(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=superuser_token_headers,
        json={"name": role.name, "code": random_lower_string()},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Role name already exists"


def test_create_role_code_already_exists(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=superuser_token_headers,
        json={"name": random_lower_string(), "code": role.code},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Role code already exists"


def test_read_role(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    r = client.get(
        f"{settings.API_V1_STR}/roles/{role.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["name"] == role.name


def test_read_roles(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    for index in range(3):
        create_random_role(db, name=f"{prefix}_{index}")
    r = client.get(
        f"{settings.API_V1_STR}/roles/",
        params={"quick_search": prefix, "skip": 1, "limit": 2},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 3
    assert len(data["data"]) == 2


def test_read_role_not_enough_permissions(client: TestClient, db: Session) -> None:
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(
        f"{settings.API_V1_STR}/roles/",
        headers=headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"

    role = create_random_role(db)
    r = client.get(
        f"{settings.API_V1_STR}/roles/{role.id}",
        headers=headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_update_role(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}",
        headers=superuser_token_headers,
        json={"name": "Updated", "sort": 5},
    )
    assert r.status_code == 200
    db.refresh(role)
    assert role.name == "Updated"
    assert role.sort == 5


def test_replace_role_permissions(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    permission = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}/permissions",
        headers=superuser_token_headers,
        json={"permission_ids": [str(permission.id)]},
    )
    assert r.status_code == 200
    db.refresh(role)
    assert [item.code for item in role.permissions] == ["system:user:read"]

    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}/permissions",
        headers=superuser_token_headers,
        json={"permission_ids": []},
    )
    assert r.status_code == 200
    db.refresh(role)
    assert role.permissions == []


def test_update_role_not_enough_permissions(client: TestClient, db: Session) -> None:
    role = create_random_role(db)
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}",
        headers=headers,
        json={"name": "Updated"},
    )
    assert r.status_code == 403


def test_delete_role(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    role_id = role.id
    r = client.delete(
        f"{settings.API_V1_STR}/roles/{role_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    db.expire_all()
    assert db.get(type(role), role_id) is None


def test_delete_role_not_enough_permissions(client: TestClient, db: Session) -> None:
    role = create_random_role(db)
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.delete(
        f"{settings.API_V1_STR}/roles/{role.id}",
        headers=headers,
    )
    assert r.status_code == 403


def test_replace_role_permissions_replaces_whole_set(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    user_read = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()
    role_read = db.exec(
        select(Permission).where(Permission.code == "system:role:read")
    ).one()

    assert (
        client.put(
            f"{settings.API_V1_STR}/roles/{role.id}/permissions",
            headers=superuser_token_headers,
            json={"permission_ids": [str(user_read.id)]},
        ).status_code
        == 200
    )
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}/permissions",
        headers=superuser_token_headers,
        json={"permission_ids": [str(role_read.id)]},
    )
    assert r.status_code == 200
    db.refresh(role)
    assert [item.code for item in role.permissions] == ["system:role:read"]


def test_role_permission_changes_take_effect_immediately(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    """Granting or revoking a role's permission works without re-login."""
    role = create_random_role(db)
    email = random_email()
    headers = authentication_token_from_email(client=client, email=email, db=db)
    user = crud.get_user_by_email(session=db, email=email)
    assert user is not None
    assert (
        client.put(
            f"{settings.API_V1_STR}/users/{user.id}/roles",
            headers=superuser_token_headers,
            json={"role_ids": [str(role.id)]},
        ).status_code
        == 200
    )

    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=headers).status_code == 403
    )
    assert (
        client.get(f"{settings.API_V1_STR}/roles/", headers=headers).status_code == 403
    )

    user_read = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}/permissions",
        headers=superuser_token_headers,
        json={"permission_ids": [str(user_read.id)]},
    )
    assert r.status_code == 200

    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=headers).status_code == 200
    )
    me = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert "system:user:read" in body["permissions"]
    system_menu = next(node for node in body["menus"] if node["code"] == "system")
    assert [child["code"] for child in system_menu["children"]] == ["system.users"]

    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}/permissions",
        headers=superuser_token_headers,
        json={"permission_ids": []},
    )
    assert r.status_code == 200

    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=headers).status_code == 403
    )
    revoked = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert revoked.status_code == 200
    assert "system:user:read" not in revoked.json()["permissions"]
    menu_codes = {node["code"] for node in revoked.json()["menus"]}
    assert "system" not in menu_codes


def test_create_role_not_enough_permissions(client: TestClient, db: Session) -> None:
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=headers,
        json={"name": random_lower_string(), "code": random_lower_string()},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_replace_role_permissions_not_enough_permissions(
    client: TestClient, db: Session
) -> None:
    role = create_random_role(db)
    permission = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}/permissions",
        headers=headers,
        json={"permission_ids": [str(permission.id)]},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"
    db.refresh(role)
    assert role.permissions == []


def test_role_crud_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    missing_id = uuid.uuid4()
    assert (
        client.get(
            f"{settings.API_V1_STR}/roles/{missing_id}",
            headers=superuser_token_headers,
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"{settings.API_V1_STR}/roles/{missing_id}",
            headers=superuser_token_headers,
            json={"name": "Updated"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"{settings.API_V1_STR}/roles/{missing_id}",
            headers=superuser_token_headers,
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"{settings.API_V1_STR}/roles/{missing_id}/permissions",
            headers=superuser_token_headers,
            json={"permission_ids": []},
        ).status_code
        == 404
    )


def test_update_role_rejects_duplicate_code_and_name(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    first = create_random_role(db)
    second = create_random_role(db)

    r = client.put(
        f"{settings.API_V1_STR}/roles/{first.id}",
        headers=superuser_token_headers,
        json={"code": second.code},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Role code already exists"

    r = client.put(
        f"{settings.API_V1_STR}/roles/{first.id}",
        headers=superuser_token_headers,
        json={"name": second.name},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Role name already exists"


def test_update_role_allows_keeping_own_code_and_name(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}",
        headers=superuser_token_headers,
        json={"name": role.name, "code": role.code, "status": "disabled"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "disabled"
