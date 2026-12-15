from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.core.security import create_access_token
from tests.utils.user import create_random_user
from tests.utils.utils import random_lower_string


def test_get_access_token(client: TestClient) -> None:
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    tokens = r.json()
    assert r.status_code == 200
    assert "access_token" in tokens
    assert tokens["access_token"]


def test_access_token_has_no_scopes(client: TestClient) -> None:
    from app.core.security import decode_token

    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    payload = decode_token(r.json()["access_token"])
    assert "scopes" not in payload


def test_get_access_token_incorrect_password(client: TestClient) -> None:
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": "incorrect",
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert r.status_code == 400


def test_get_access_token_inactive_user(client: TestClient, db: Session) -> None:
    password = random_lower_string()
    user = create_random_user(db, password=password, is_active=False)
    login_data = {
        "username": user.username,
        "password": password,
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert r.status_code == 400
    msg = r.json()
    assert msg["detail"] == "Inactive user"


def test_use_access_token(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/login/test-token",
        headers=superuser_token_headers,
    )
    result = r.json()
    assert r.status_code == 200
    assert "username" in result


def test_invalid_access_token(client: TestClient) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/login/test-token",
        headers={"Authorization": f"Bearer {random_lower_string()}"},
    )
    msg = r.json()
    assert r.status_code == 401
    assert msg["detail"] == "Could not validate credentials"


def test_access_token_with_invalid_user(client: TestClient) -> None:
    token = create_access_token(subject=0)
    r = client.post(
        f"{settings.API_V1_STR}/login/test-token",
        headers={"Authorization": f"Bearer {token}"},
    )
    msg = r.json()
    assert r.status_code == 401
    assert msg["detail"] == "Could not validate credentials"


def test_access_token_with_inactive_user(client: TestClient, db: Session) -> None:
    user = create_random_user(db, is_active=False)
    token = create_access_token(subject=user.id)
    r = client.post(
        f"{settings.API_V1_STR}/login/test-token",
        headers={"Authorization": f"Bearer {token}"},
    )
    msg = r.json()
    assert r.status_code == 401
    assert msg["detail"] == "Inactive user"


def test_permission_revoked_takes_effect_immediately(
    client: TestClient, db: Session
) -> None:
    """A token issued before a revocation must lose access at once."""
    from app.crud import role as role_crud
    from app.crud import user as user_crud
    from app.models.role import RoleStatus, RoleUpdate
    from tests.utils.role import create_role_with_codes
    from tests.utils.user import authentication_token_from_username

    username = random_lower_string()
    role = create_role_with_codes(db, ["system:user:read"])
    headers = authentication_token_from_username(
        client=client, username=username, db=db
    )
    user = user_crud.get_user_by_username(session=db, username=username)
    assert user is not None and role.id is not None
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=headers).status_code == 200
    )

    role_crud.update_role(
        session=db, db_role=role, role_update=RoleUpdate(status=RoleStatus.disabled)
    )

    r = client.get(f"{settings.API_V1_STR}/users/", headers=headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"
