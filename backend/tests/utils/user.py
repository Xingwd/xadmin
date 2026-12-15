from collections.abc import Sequence

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.crud import role as role_crud
from app.crud import user as crud
from app.models.user import User, UserCreate, UserUpdate
from tests.utils.role import create_role_with_codes
from tests.utils.utils import random_lower_string


def user_authentication_headers(
    *, client: TestClient, username: str, password: str
) -> dict[str, str]:
    data = {"username": username, "password": password}

    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=data)
    response = r.json()
    auth_token = response["access_token"]
    headers = {"Authorization": f"Bearer {auth_token}"}
    return headers


def create_random_user(
    db: Session,
    password: str | None = None,
    is_active: bool = True,
    is_superuser: bool = False,
) -> User:
    username = random_lower_string()
    password = password or random_lower_string()
    user_in = UserCreate(
        username=username,
        password=password,
        is_active=is_active,
        is_superuser=is_superuser,
    )
    user = crud.create_user(session=db, user_create=user_in)
    return user


def authentication_token_from_username(
    *,
    client: TestClient,
    username: str,
    db: Session,
    permission_codes: Sequence[str] | None = None,
) -> dict[str, str]:
    """Return a valid token for the user with the given username.

    The user is created if missing and attached to a role holding the requested
    permission codes.
    """
    if permission_codes is None:
        permission_codes = []
    role = create_role_with_codes(db, permission_codes)
    if role.id is None:
        raise Exception("Role id not set")

    password = random_lower_string()
    user = crud.get_user_by_username(session=db, username=username)
    if not user:
        user = crud.create_user(
            session=db,
            user_create=UserCreate(
                username=username, password=password, is_superuser=False
            ),
        )
    else:
        user = crud.update_user(
            session=db, db_user=user, user_update=UserUpdate(password=password)
        )

    if user.id is None:
        raise Exception("User id not set")
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    return user_authentication_headers(
        client=client, username=username, password=password
    )
