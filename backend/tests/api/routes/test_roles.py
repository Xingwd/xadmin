from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.models import Permission, Role
from tests.utils.role import create_random_role
from tests.utils.user import authentication_token_from_username
from tests.utils.utils import random_lower_string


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


def test_read_role_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/roles/00000000-0000-0000-0000-000000000000",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404


def test_read_roles_with_search_sort_and_pagination(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    for index in range(3):
        create_random_role(db, name=f"{prefix}_{index}")
    r = client.get(
        f"{settings.API_V1_STR}/roles/",
        params={
            "quick_search": prefix,
            "skip": 0,
            "limit": 2,
            "order_by": "name",
            "order_direction": "asc",
        },
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 3
    assert len(data["data"]) == 2
    assert data["data"][0]["name"] == f"{prefix}_0"


def test_read_roles_invalid_order_field(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/roles/",
        params={"order_by": "not_a_column"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 400


def test_update_role(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}",
        headers=superuser_token_headers,
        json={"name": "Updated", "sort": 5, "status": "disabled"},
    )
    assert r.status_code == 200
    db.refresh(role)
    assert role.name == "Updated"
    assert role.sort == 5
    assert role.status.value == "disabled"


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


def test_batch_delete_roles(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    first = create_random_role(db)
    second = create_random_role(db)
    first_id, second_id = first.id, second.id
    r = client.post(
        f"{settings.API_V1_STR}/roles/batch-delete",
        headers=superuser_token_headers,
        json={"ids": [str(first_id), str(second_id)]},
    )
    assert r.status_code == 200
    db.expire_all()
    assert db.get(Role, first_id) is None
    assert db.get(Role, second_id) is None


def test_roles_require_permission(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    role = create_random_role(db)
    assert (
        client.get(
            f"{settings.API_V1_STR}/roles/", headers=normal_user_token_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"{settings.API_V1_STR}/roles/{role.id}",
            headers=normal_user_token_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{settings.API_V1_STR}/roles/",
            headers=normal_user_token_headers,
            json={"name": "X", "code": random_lower_string()},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{settings.API_V1_STR}/roles/{role.id}",
            headers=normal_user_token_headers,
            json={"name": "Updated"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{settings.API_V1_STR}/roles/{role.id}/permissions",
            headers=normal_user_token_headers,
            json={"permission_ids": []},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"{settings.API_V1_STR}/roles/{role.id}",
            headers=normal_user_token_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{settings.API_V1_STR}/roles/batch-delete",
            headers=normal_user_token_headers,
            json={"ids": [str(role.id)]},
        ).status_code
        == 403
    )


def test_role_manager_can_manage_roles_without_user_permission(
    client: TestClient, db: Session
) -> None:
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=[
            "system:role:read",
            "system:role:create",
            "system:role:update",
            "system:role:delete",
        ],
        db=db,
    )
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=headers,
        json={"name": "Role Manager", "code": random_lower_string()},
    )
    assert r.status_code == 201
    role_id = r.json()["id"]
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role_id}/permissions",
        headers=headers,
        json={"permission_ids": []},
    )
    assert r.status_code == 200
    assert (
        client.delete(
            f"{settings.API_V1_STR}/roles/{role_id}", headers=headers
        ).status_code
        == 200
    )


def test_replace_role_permissions_rejects_unknown_permission(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    import uuid

    role = create_random_role(db)
    r = client.put(
        f"{settings.API_V1_STR}/roles/{role.id}/permissions",
        headers=superuser_token_headers,
        json={"permission_ids": [str(uuid.uuid4())]},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Permission not found"
