import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import crud
from app.core.config import settings
from app.core.security import ALGORITHM, create_access_token, verify_password
from app.crud import role as role_crud
from app.models.operation_log import OperationLog
from app.models.permission import Permission
from app.models.role import RoleStatus, RoleUpdate
from app.models.user import User, UserCreate
from tests.utils.role import create_role_with_codes
from tests.utils.user import (
    authentication_token_from_email,
    create_random_user,
    user_authentication_headers,
)
from tests.utils.utils import random_email, random_lower_string


def test_get_users_superuser_me(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=superuser_token_headers)
    assert r.status_code == 200
    current_user = r.json()
    assert current_user["is_active"] is True
    assert current_user["is_superuser"] is True
    assert current_user["email"] == settings.FIRST_SUPERUSER
    assert current_user["permissions"] == ["*"]
    assert isinstance(current_user["menus"], list)
    assert "username" not in current_user
    assert "hashed_password" not in current_user
    assert "password" not in current_user


def test_get_users_normal_user_me(client: TestClient, db: Session) -> None:
    headers = authentication_token_from_email(
        client=client,
        email=settings.EMAIL_TEST_USER,
        permission_codes=["system:user:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200
    current_user = r.json()
    assert current_user["is_superuser"] is False
    assert current_user["permissions"] == ["system:user:read"]
    assert "menus" in current_user


def test_get_users_me_menus_filtered_by_permission(
    client: TestClient, db: Session
) -> None:
    from tests.utils.menu import create_menus

    permission = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()
    menus = create_menus(db)
    users_menu = next(menu for menu in menus if menu.code == "system.users")
    users_menu.visibility_permission_id = permission.id
    db.add(users_menu)
    db.commit()

    headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:user:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200
    tree = r.json()["menus"]
    system_node = next(node for node in tree if node["code"] == "system")
    assert [child["code"] for child in system_node["children"]] == ["system.users"]


def test_get_me_requires_authentication(client: TestClient) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/me")
    assert r.status_code == 401


def test_get_me_with_invalid_token(client: TestClient) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/me",
        headers={"Authorization": f"Bearer {random_lower_string()}"},
    )
    assert r.status_code == 401


def test_get_me_requires_authentication_only(client: TestClient, db: Session) -> None:
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["permissions"] == []


def test_unauthenticated_request_returns_401(client: TestClient) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/")
    assert r.status_code == 401


def test_create_user_new_email(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    with (
        patch("app.utils.send_email", return_value=None),
        patch("app.core.config.settings.SMTP_HOST", "smtp.example.com"),
        patch("app.core.config.settings.SMTP_USER", "admin@example.com"),
    ):
        email = random_email()
        password = random_lower_string()
        data = {"email": email, "password": password}
        r = client.post(
            f"{settings.API_V1_STR}/users/",
            headers=superuser_token_headers,
            json=data,
        )
        assert r.status_code == 201
        created_user = r.json()
        user = crud.get_user_by_email(session=db, email=email)
        assert user
        assert user.email == created_user["email"]


def test_get_existing_user_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    email = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=email, password=password)
    user = crud.create_user(session=db, user_create=user_in)
    r = client.get(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    api_user = r.json()
    existing_user = crud.get_user_by_email(session=db, email=email)
    assert existing_user
    assert existing_user.email == api_user["email"]


def test_get_non_existing_user_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json() == {"detail": "User not found"}


def test_get_existing_user_permissions_error(
    db: Session,
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    user = create_random_user(db)

    r = client.get(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json() == {"detail": "Not enough permissions"}


def test_superuser_bypasses_permission_check(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/", headers=superuser_token_headers)
    assert r.status_code == 200


def test_create_user_existing_email(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    email = random_email()
    password = random_lower_string()
    user_in = UserCreate(email=email, password=password)
    crud.create_user(session=db, user_create=user_in)
    data = {"email": email, "password": password}
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 409


def test_create_user_by_normal_user(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    email = random_email()
    password = random_lower_string()
    data = {"email": email, "password": password}
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=normal_user_token_headers,
        json=data,
    )
    assert r.status_code == 403


def test_retrieve_users(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    for _ in range(2):
        crud.create_user(
            session=db,
            user_create=UserCreate(
                email=random_email(), password=random_lower_string()
            ),
        )

    r = client.get(f"{settings.API_V1_STR}/users/", headers=superuser_token_headers)
    all_users = r.json()

    assert len(all_users["data"]) > 1
    assert "count" in all_users
    for item in all_users["data"]:
        assert "email" in item


def test_retrieve_users_with_quick_search_and_pagination(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    emails = [f"{prefix}_{suffix}@example.com" for suffix in ("a", "b", "c")]
    for email in emails:
        crud.create_user(
            session=db,
            user_create=UserCreate(email=email, password=random_lower_string()),
        )

    r = client.get(
        f"{settings.API_V1_STR}/users/",
        params={
            "quick_search": prefix,
            "skip": 1,
            "limit": 1,
            "order_by": "email",
            "order_direction": "asc",
        },
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 3
    assert [item["email"] for item in data["data"]] == [emails[1]]


def test_quick_search_treats_like_wildcards_literally(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    emails = [f"{prefix}_{suffix}@example.com" for suffix in ("a", "b")]
    for email in emails:
        crud.create_user(
            session=db,
            user_create=UserCreate(email=email, password=random_lower_string()),
        )

    r = client.get(
        f"{settings.API_V1_STR}/users/",
        params={"quick_search": f"{prefix}%"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["data"] == []

    r = client.get(
        f"{settings.API_V1_STR}/users/",
        params={"quick_search": f"{prefix}_"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["count"] == 2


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


def test_update_user_me(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    full_name = "Updated Name"
    email = random_email()
    data = {"full_name": full_name, "email": email}
    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=normal_user_token_headers,
        json=data,
    )
    assert r.status_code == 200
    updated_user = r.json()
    assert updated_user["email"] == email
    assert updated_user["full_name"] == full_name

    user_db = db.exec(select(User).where(User.email == email)).first()
    assert user_db
    assert user_db.email == email
    assert user_db.full_name == full_name


def test_update_password_me(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    new_password = random_lower_string()
    data = {
        "current_password": settings.FIRST_SUPERUSER_PASSWORD,
        "new_password": new_password,
    }
    r = client.patch(
        f"{settings.API_V1_STR}/users/me/password",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 200
    assert r.json()["message"] == "Password updated successfully"

    user_db = db.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    assert user_db
    verified, _ = verify_password(new_password, user_db.hashed_password)
    assert verified

    old_data = {
        "current_password": new_password,
        "new_password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    r = client.patch(
        f"{settings.API_V1_STR}/users/me/password",
        headers=superuser_token_headers,
        json=old_data,
    )
    db.refresh(user_db)
    assert r.status_code == 200
    verified, _ = verify_password(
        settings.FIRST_SUPERUSER_PASSWORD, user_db.hashed_password
    )
    assert verified


def test_update_password_me_incorrect_password(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    new_password = random_lower_string()
    data = {"current_password": new_password, "new_password": new_password}
    r = client.patch(
        f"{settings.API_V1_STR}/users/me/password",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Incorrect password"
    # 旧密码仍可登录，未被错误请求改动
    old_login = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={
            "username": settings.FIRST_SUPERUSER,
            "password": settings.FIRST_SUPERUSER_PASSWORD,
        },
    )
    assert old_login.status_code == 200


def test_update_user_me_email_exists(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    email = random_email()
    user = crud.create_user(
        session=db, user_create=UserCreate(email=email, password=random_lower_string())
    )

    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=normal_user_token_headers,
        json={"email": user.email},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "User with this email already exists"


def test_update_password_me_same_password_error(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    data = {
        "current_password": settings.FIRST_SUPERUSER_PASSWORD,
        "new_password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    r = client.patch(
        f"{settings.API_V1_STR}/users/me/password",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "New password cannot be the same as the current one"


def test_register_user(client: TestClient, db: Session) -> None:
    settings.OPEN_REGISTRATION = True
    try:
        email = random_email()
        password = random_lower_string()
        full_name = random_lower_string()
        data = {"email": email, "password": password, "full_name": full_name}
        r = client.post(f"{settings.API_V1_STR}/users/signup", json=data)
        assert r.status_code == 201
        created_user = r.json()
        assert created_user["email"] == email
        assert created_user["full_name"] == full_name

        user_db = db.exec(select(User).where(User.email == email)).first()
        assert user_db
        verified, _ = verify_password(password, user_db.hashed_password)
        assert verified
    finally:
        settings.OPEN_REGISTRATION = False


def test_register_user_closed(client: TestClient) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/users/signup",
        json={
            "email": random_email(),
            "password": random_lower_string(),
        },
    )
    assert r.status_code == 403


def test_register_user_already_exists_error(client: TestClient) -> None:
    settings.OPEN_REGISTRATION = True
    try:
        data = {
            "email": settings.FIRST_SUPERUSER,
            "password": random_lower_string(),
            "full_name": random_lower_string(),
        }
        r = client.post(f"{settings.API_V1_STR}/users/signup", json=data)
        assert r.status_code == 400
        assert (
            r.json()["detail"]
            == "The user with this email already exists in the system"
        )
    finally:
        settings.OPEN_REGISTRATION = False


def test_update_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    email = random_email()
    user = crud.create_user(
        session=db, user_create=UserCreate(email=email, password=random_lower_string())
    )

    data = {"full_name": "Updated_full_name"}
    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json=data,
    )
    assert r.status_code == 200
    assert r.json()["full_name"] == "Updated_full_name"

    db.refresh(user)
    assert user.full_name == "Updated_full_name"


def test_update_user_does_not_clear_roles(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    user = create_random_user(db)
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json={"full_name": "Renamed"},
    )
    assert r.status_code == 200
    db.refresh(user)
    assert [item.id for item in user.roles] == [role.id]


def test_replace_user_roles_and_effective_permissions(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    second = create_role_with_codes(db, ["system:role:read"])
    user = create_random_user(db)

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}/roles",
        headers=superuser_token_headers,
        json={"role_ids": [str(role.id), str(second.id)]},
    )
    assert r.status_code == 200
    db.refresh(user)
    assert {item.id for item in user.roles} == {role.id, second.id}

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}/roles",
        headers=superuser_token_headers,
        json={"role_ids": []},
    )
    assert r.status_code == 200
    db.refresh(user)
    assert user.roles == []


def test_update_user_not_exists(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.put(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
        json={"full_name": "Updated_full_name"},
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "The user with this id does not exist in the system"


def test_update_user_email_exists(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    user2 = create_random_user(db)

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json={"email": user2.email},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "User with this email already exists"


def test_delete_user_me(client: TestClient, db: Session) -> None:
    user = create_random_user(db)
    headers = authentication_token_from_email(client=client, email=user.email, db=db)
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


def test_delete_user_super_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.delete(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["message"] == "User deleted successfully"


def test_delete_user_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "User not found"


def test_delete_user_current_super_user_error(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    super_user = crud.get_user_by_email(session=db, email=settings.FIRST_SUPERUSER)
    assert super_user
    r = client.delete(
        f"{settings.API_V1_STR}/users/{super_user.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Users are not allowed to delete themselves"


def test_delete_user_without_privileges(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.delete(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_access_token_contains_identity_only(client: TestClient) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={
            "username": settings.FIRST_SUPERUSER,
            "password": settings.FIRST_SUPERUSER_PASSWORD,
        },
    )
    assert r.status_code == 200
    payload = jwt.decode(
        r.json()["access_token"], settings.SECRET_KEY, algorithms=[ALGORITHM]
    )
    assert set(payload) == {"sub", "exp"}


def test_permission_revoked_takes_effect_immediately(
    client: TestClient, db: Session
) -> None:
    """A token issued before a revocation must lose access at once."""
    role = create_role_with_codes(db, ["system:user:read"])
    email = random_email()
    headers = user_headers_with_role(client=client, db=db, email=email, role=role)

    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=headers).status_code == 200
    )

    role_crud.update_role(
        session=db, db_role=role, role_update=RoleUpdate(status=RoleStatus.disabled)
    )

    r = client.get(f"{settings.API_V1_STR}/users/", headers=headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_removing_grant_takes_effect_immediately(
    client: TestClient, db: Session
) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    email = random_email()
    headers = user_headers_with_role(client=client, db=db, email=email, role=role)

    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=headers).status_code == 200
    )

    role_crud.set_role_permissions(session=db, role=role, permission_ids=[])

    r = client.get(f"{settings.API_V1_STR}/users/", headers=headers)
    assert r.status_code == 403


def test_access_token_with_missing_subject(client: TestClient) -> None:
    token = jwt.encode(
        {"exp": datetime.now(UTC) + timedelta(minutes=5)},
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    r = client.get(
        f"{settings.API_V1_STR}/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 401


def test_access_token_with_malformed_subject(client: TestClient) -> None:
    token = jwt.encode(
        {"sub": "not-a-uuid", "exp": datetime.now(UTC) + timedelta(minutes=5)},
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    r = client.get(
        f"{settings.API_V1_STR}/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 401


def test_inactive_user_token_returns_401(client: TestClient, db: Session) -> None:
    user = create_random_user(db, is_active=False)
    token = create_access_token(user.id)
    r = client.get(
        f"{settings.API_V1_STR}/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 401
    assert r.json()["detail"] == "Inactive user"


def test_removing_user_roles_takes_effect_immediately(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    email = random_email()
    headers = authentication_token_from_email(client=client, email=email, db=db)
    user = crud.get_user_by_email(session=db, email=email)
    assert user is not None
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=headers).status_code == 200
    )

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}/roles",
        headers=superuser_token_headers,
        json={"role_ids": []},
    )
    assert r.status_code == 200

    revoked = client.get(f"{settings.API_V1_STR}/users/", headers=headers)
    assert revoked.status_code == 403


def test_read_users_requires_permission(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/", headers=normal_user_token_headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_update_user_requires_permission(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=normal_user_token_headers,
        json={"full_name": "Nope"},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_replace_user_roles_requires_permission(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    role = create_role_with_codes(db, ["system:user:read"])
    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}/roles",
        headers=normal_user_token_headers,
        json={"role_ids": [str(role.id)]},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_read_users_response_contract_lists_roles(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    email = random_email()
    user = crud.create_user(
        session=db, user_create=UserCreate(email=email, password=random_lower_string())
    )
    role = create_role_with_codes(db, ["system:user:read"])
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    r = client.get(
        f"{settings.API_V1_STR}/users/",
        params={"quick_search": email},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"data", "count"}
    assert body["count"] == 1
    assert len(body["data"]) == 1
    row = body["data"][0]
    assert row["email"] == email
    assert row["roles"] == [{"id": str(role.id), "name": role.name, "code": role.code}]


def test_read_users_supports_sorting_and_offset_pagination(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    emails = sorted(f"{prefix}_{suffix}@example.com" for suffix in ("b", "c", "a"))
    for email in emails:
        crud.create_user(
            session=db,
            user_create=UserCreate(email=email, password=random_lower_string()),
        )

    asc = client.get(
        f"{settings.API_V1_STR}/users/",
        params={
            "quick_search": prefix,
            "order_by": "email",
            "order_direction": "asc",
        },
        headers=superuser_token_headers,
    )
    assert asc.status_code == 200
    assert [item["email"] for item in asc.json()["data"]] == emails

    desc_page = client.get(
        f"{settings.API_V1_STR}/users/",
        params={
            "quick_search": prefix,
            "order_by": "email",
            "order_direction": "desc",
            "skip": 1,
            "limit": 1,
        },
        headers=superuser_token_headers,
    )
    assert desc_page.status_code == 200
    body = desc_page.json()
    assert body["count"] == 3
    assert [item["email"] for item in body["data"]] == [emails[1]]


def test_search_users_matches_full_name(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    marker = random_lower_string()[:12]
    email = random_email()
    crud.create_user(
        session=db,
        user_create=UserCreate(
            email=email, password=random_lower_string(), full_name=f"Name {marker}"
        ),
    )

    r = client.get(
        f"{settings.API_V1_STR}/users/",
        params={"quick_search": marker},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert [item["email"] for item in r.json()["data"]] == [email]


def test_update_user_is_active_only_preserves_other_fields(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    role = create_role_with_codes(db, ["system:user:read"])
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])
    db.refresh(user)
    original_name = user.full_name

    r = client.put(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
        json={"is_active": False},
    )
    assert r.status_code == 200
    assert r.json()["is_active"] is False
    db.refresh(user)
    assert user.is_active is False
    assert user.full_name == original_name
    assert [item.id for item in user.roles] == [role.id]


def user_headers_with_role(
    *, client: TestClient, db: Session, email: str, role: object
) -> dict[str, str]:
    from app.models.role import Role

    headers = authentication_token_from_email(client=client, email=email, db=db)
    user = crud.get_user_by_email(session=db, email=email)
    assert user is not None
    assert isinstance(role, Role)
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])
    return headers


def test_read_user_home_and_own_logs_without_permissions(
    client: TestClient, db: Session
) -> None:
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    assert (
        client.get(f"{settings.API_V1_STR}/users/home", headers=headers).status_code
        == 200
    )
    r = client.get(f"{settings.API_V1_STR}/users/operation-logs", headers=headers)
    assert r.status_code == 200
    body = r.json()
    # 登录端点本身会写一条审计日志，因此至少有一条本人记录
    assert body["count"] >= 1
    assert all(item["title"] == "登录" for item in body["data"])


def test_read_own_logs_returns_only_own_rows_newest_first(
    client: TestClient, db: Session
) -> None:
    user = create_random_user(db)
    other = create_random_user(db)
    now = datetime.now(UTC)
    for offset, title in enumerate(("earlier", "latest")):
        db.add(
            OperationLog(
                user_id=user.id,
                user_email=user.email,
                title=title,
                request_method="PATCH",
                request_path="/api/v1/users/me",
                response_status_code=200,
                created_at=now + timedelta(minutes=offset),
            )
        )
    db.add(
        OperationLog(
            user_id=other.id,
            user_email=other.email,
            title="someone else",
            request_method="PATCH",
            request_path="/api/v1/users/me",
            response_status_code=200,
            created_at=now + timedelta(minutes=5),
        )
    )
    db.commit()
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}

    r = client.get(
        f"{settings.API_V1_STR}/users/operation-logs",
        headers=headers,
        params={"limit": 1},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 2
    assert [item["title"] for item in body["data"]] == ["latest"]

    r = client.get(
        f"{settings.API_V1_STR}/users/operation-logs",
        headers=headers,
        params={"skip": 1, "limit": 1},
    )
    assert r.status_code == 200
    assert [item["title"] for item in r.json()["data"]] == ["earlier"]


def test_read_own_logs_requires_authentication(client: TestClient) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/operation-logs")
    assert r.status_code == 401


def test_update_password_me_invalidates_old_password(
    client: TestClient, db: Session
) -> None:
    email = random_email()
    old_password = random_lower_string()
    new_password = random_lower_string()
    crud.create_user(
        session=db,
        user_create=UserCreate(email=email, password=old_password),
    )
    headers = user_authentication_headers(
        client=client, email=email, password=old_password
    )

    r = client.patch(
        f"{settings.API_V1_STR}/users/me/password",
        headers=headers,
        json={"current_password": old_password, "new_password": new_password},
    )
    assert r.status_code == 200

    old_login = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={"username": email, "password": old_password},
    )
    assert old_login.status_code == 400
    new_login = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={"username": email, "password": new_password},
    )
    assert new_login.status_code == 200


def test_me_responses_never_expose_password(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    email = random_email()
    password = random_lower_string()
    user = crud.create_user(
        session=db,
        user_create=UserCreate(email=email, password=password, full_name="Pwd Check"),
    )
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}

    for response in (
        client.get(f"{settings.API_V1_STR}/users/me", headers=headers),
        client.patch(
            f"{settings.API_V1_STR}/users/me",
            headers=headers,
            json={"full_name": "Updated Pwd Check"},
        ),
        client.get(
            f"{settings.API_V1_STR}/users/{user.id}", headers=superuser_token_headers
        ),
    ):
        assert response.status_code == 200
        assert "password" not in response.json()
        assert "hashed_password" not in response.json()

    listing = client.get(
        f"{settings.API_V1_STR}/users/",
        params={"quick_search": email},
        headers=superuser_token_headers,
    )
    assert listing.status_code == 200
    for row in listing.json()["data"]:
        assert "password" not in row
        assert "hashed_password" not in row


def test_update_user_me_can_clear_full_name_without_changing_email(
    client: TestClient, db: Session
) -> None:
    email = random_email()
    user = crud.create_user(
        session=db,
        user_create=UserCreate(
            email=email, password=random_lower_string(), full_name="Has Name"
        ),
    )
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}

    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=headers,
        json={"full_name": None, "email": None},
    )
    assert r.status_code == 200
    assert r.json()["full_name"] is None
    assert r.json()["email"] == email
    db.refresh(user)
    assert user.full_name is None
    assert user.email == email
