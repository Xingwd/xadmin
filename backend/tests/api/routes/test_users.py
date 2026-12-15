from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.core.security import verify_password
from app.crud import role as role_crud
from app.crud import user as crud
from app.models.user import User, UserCreate
from tests.utils.role import create_role_with_codes
from tests.utils.user import authentication_token_from_username, create_random_user
from tests.utils.utils import random_lower_string


def test_get_users_superuser_me(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=superuser_token_headers)
    current_user = r.json()
    assert r.status_code == 200
    assert current_user["is_active"] is True
    assert current_user["is_superuser"]
    assert current_user["username"] == settings.FIRST_SUPERUSER
    assert current_user["permissions"] == ["*"]
    root_codes = [menu["code"] for menu in current_user["menus"]]
    assert {"home", "routine", "system"} <= set(root_codes)


def test_get_users_normal_user_me(db: Session, client: TestClient) -> None:
    headers = authentication_token_from_username(
        client=client,
        username=settings.TEST_USER,
        permission_codes=["system:user:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    current_user = r.json()
    assert r.status_code == 200
    assert current_user["is_superuser"] is False
    assert current_user["permissions"] == ["system:user:read"]
    system_menu = next(
        menu for menu in current_user["menus"] if menu["code"] == "system"
    )
    assert [child["code"] for child in system_menu["children"]] == ["system.users"]


def test_get_me_requires_authentication_only(client: TestClient, db: Session) -> None:
    headers = authentication_token_from_username(
        client=client, username=random_lower_string(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["permissions"] == []


def test_create_user_new_username(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_lower_string()
    password = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=superuser_token_headers,
        json={"username": username, "password": password},
    )
    assert 200 <= r.status_code < 300
    user = crud.get_user_by_username(session=db, username=username)
    assert user and user.username == username


def test_get_existing_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.get(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["username"] == user.username


def test_get_existing_user_permissions_error(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/0",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json() == {"detail": "Not enough permissions"}


def test_create_user_existing_username(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_lower_string()
    password = random_lower_string()
    crud.create_user(
        session=db, user_create=UserCreate(username=username, password=password)
    )
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=superuser_token_headers,
        json={"username": username, "password": password},
    )
    assert r.status_code == 409


def test_create_user_by_normal_user(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=normal_user_token_headers,
        json={"username": random_lower_string(), "password": random_lower_string()},
    )
    assert r.status_code == 403


def test_retrieve_users_with_quick_search_and_pagination(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    usernames = [f"{prefix}_a", f"{prefix}_b", f"{prefix}_c"]
    for username in usernames:
        crud.create_user(
            session=db,
            user_create=UserCreate(username=username, password=random_lower_string()),
        )

    r = client.get(
        f"{settings.API_V1_STR}/users/",
        params={
            "quick_search": prefix,
            "skip": 2,
            "limit": 1,
            "order_by": "username",
            "order_direction": "asc",
        },
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 3
    assert [item["username"] for item in data["data"]] == [usernames[1]]


def test_retrieve_users_with_error_order_params(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/",
        params={"order_by": random_lower_string()},
        headers=superuser_token_headers,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Invalid order field"


def test_update_user_me(client: TestClient, db: Session) -> None:
    username = random_lower_string()
    headers = authentication_token_from_username(
        client=client, username=username, db=db
    )
    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=headers,
        json={"full_name": "Updated Name"},
    )
    assert r.status_code == 200
    user_db = db.exec(select(User).where(User.username == username)).first()
    assert user_db and user_db.full_name == "Updated Name"


def test_register_user(client: TestClient, db: Session) -> None:
    settings.OPEN_REGISTRATION = True
    username = random_lower_string()
    password = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/users/signup",
        json={"username": username, "password": password, "full_name": "Full"},
    )
    settings.OPEN_REGISTRATION = False
    assert r.status_code == 201
    user_db = db.exec(select(User).where(User.username == username)).first()
    assert user_db and user_db.full_name == "Full"
    assert verify_password(password, user_db.hashed_password)[0]


def test_register_user_closed(client: TestClient) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/users/signup",
        json={"username": random_lower_string(), "password": random_lower_string()},
    )
    assert r.status_code == 403


def test_update_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json={"full_name": "Updated_full_name"},
    )
    assert r.status_code == 200
    db.refresh(user)
    assert user.full_name == "Updated_full_name"


def test_update_user_does_not_clear_roles(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    user = create_random_user(db)
    assert role.id is not None
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json={"full_name": "Renamed"},
    )
    assert r.status_code == 200
    db.refresh(user)
    assert [item.id for item in user.roles] == [role.id]


def test_replace_user_roles(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    user = create_random_user(db)
    assert role.id is not None

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}/roles",
        headers=superuser_token_headers,
        json={"role_ids": [role.id]},
    )
    assert r.status_code == 200
    db.refresh(user)
    assert [item.id for item in user.roles] == [role.id]

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}/roles",
        headers=superuser_token_headers,
        json={"role_ids": []},
    )
    assert r.status_code == 200
    db.refresh(user)
    assert user.roles == []


def test_delete_user_me(client: TestClient, db: Session) -> None:
    user = create_random_user(db)
    headers = authentication_token_from_username(
        client=client, username=user.username, db=db
    )
    r = client.delete(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200
    assert db.exec(select(User).where(User.id == user.id)).first() is None


def test_delete_user_me_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/users/me",
        headers=superuser_token_headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Super users are not allowed to delete themselves"


def test_read_user_home_and_own_logs_without_permissions(
    client: TestClient, db: Session
) -> None:
    headers = authentication_token_from_username(
        client=client, username=random_lower_string(), db=db
    )
    assert (
        client.get(f"{settings.API_V1_STR}/users/home", headers=headers).status_code
        == 200
    )
    assert (
        client.get(
            f"{settings.API_V1_STR}/users/operation-logs", headers=headers
        ).status_code
        == 200
    )
