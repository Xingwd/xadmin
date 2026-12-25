from collections.abc import Sequence

from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings
from app.crud import role as role_crud
from app.models import Permission, Role, User, UserCreate, UserUpdate
from app.models.role import RoleCreate
from tests.utils.utils import random_email, random_lower_string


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
    *,
    password: str | None = None,
    is_active: bool = True,
    is_superuser: bool = False,
    username: str | None = None,
    email: str | None = None,
) -> User:
    email = email or random_email()
    password = password or random_lower_string()
    user_in = UserCreate(
        email=email,
        username=username or random_lower_string()[:20],
        password=password,
        is_active=is_active,
        is_superuser=is_superuser,
    )
    return crud.create_user(session=db, user_create=user_in)


def create_role_with_codes(db: Session, codes: Sequence[str]) -> Role:
    from sqlmodel import select

    permissions = db.exec(
        select(Permission).where(Permission.code.in_(list(codes)))
    ).all()
    role_create = RoleCreate(name=random_lower_string(), code=random_lower_string())
    role = role_crud.create_role(session=db, role_create=role_create)
    role_crud.set_role_permissions(
        session=db,
        role=role,
        permission_ids=[permission.id for permission in permissions],
    )
    return role


def authentication_token_from_username(
    *,
    client: TestClient,
    username: str,
    db: Session,
    password: str | None = None,
    permission_codes: Sequence[str] = (),
) -> dict[str, str]:
    """Return a valid token for the user, creating it and its role if needed."""
    password = password or random_lower_string()
    user = crud.get_user_by_username(session=db, username=username)
    if not user:
        user = create_random_user(
            db,
            username=username,
            email=random_email() if "@" not in username else username,
            password=password,
        )
    else:
        user = crud.update_user(
            session=db, db_user=user, user_in=UserUpdate(password=password)
        )
    if permission_codes:
        role = create_role_with_codes(db, permission_codes)
        role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    return user_authentication_headers(
        client=client, username=username, password=password
    )


def authentication_token_from_email(
    *, client: TestClient, email: str, db: Session
) -> dict[str, str]:
    """Return a valid token for the user with given email.

    If the user doesn't exist it is created first.
    """
    password = random_lower_string()
    user = crud.get_user_by_email(session=db, email=email)
    if not user:
        user_in_create = UserCreate(
            email=email, username=random_lower_string()[:20], password=password
        )
        user = crud.create_user(session=db, user_create=user_in_create)
    else:
        user_in_update = UserUpdate(password=password)
        if not user.id:
            raise Exception("User id not set")
        user = crud.update_user(session=db, db_user=user, user_in=user_in_update)

    return user_authentication_headers(client=client, username=email, password=password)
