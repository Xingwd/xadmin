from fastapi.testclient import TestClient
from sqlmodel import Session, select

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
