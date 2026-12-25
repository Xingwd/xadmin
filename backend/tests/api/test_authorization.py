from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.crud import role as role_crud
from app.models import Permission, RoleStatus
from tests.utils.user import authentication_token_from_username
from tests.utils.utils import random_lower_string


def test_revoking_role_permission_takes_effect_immediately(
    client: TestClient, db: Session
) -> None:
    username = random_lower_string()[:20]
    headers = authentication_token_from_username(
        client=client,
        username=username,
        permission_codes=["system:role:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/roles/", headers=headers).status_code == 200
    )

    from app.crud import user as user_crud

    db_user = user_crud.get_user_by_username(session=db, username=username)
    assert db_user is not None
    role = db_user.roles[0]
    role_crud.set_role_permissions(session=db, role=role, permission_ids=[])

    r = client.get(f"{settings.API_V1_STR}/roles/", headers=headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_disabling_role_takes_effect_immediately(
    client: TestClient, db: Session
) -> None:
    username = random_lower_string()[:20]
    headers = authentication_token_from_username(
        client=client,
        username=username,
        permission_codes=["system:role:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/roles/", headers=headers).status_code == 200
    )

    from app.crud import user as user_crud

    db_user = user_crud.get_user_by_username(session=db, username=username)
    assert db_user is not None
    role = db_user.roles[0]
    role.status = RoleStatus.disabled
    db.add(role)
    db.commit()

    r = client.get(f"{settings.API_V1_STR}/roles/", headers=headers)
    assert r.status_code == 403


def test_me_reflects_revocation_immediately(client: TestClient, db: Session) -> None:
    username = random_lower_string()[:20]
    headers = authentication_token_from_username(
        client=client,
        username=username,
        permission_codes=["system:user:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.json()["permissions"] == ["system:user:read"]

    from app.crud import user as user_crud

    db_user = user_crud.get_user_by_username(session=db, username=username)
    assert db_user is not None
    role = db_user.roles[0]
    role_crud.set_role_permissions(session=db, role=role, permission_ids=[])

    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.json()["permissions"] == []


def test_deactivated_permission_is_ignored(client: TestClient, db: Session) -> None:
    username = random_lower_string()[:20]
    headers = authentication_token_from_username(
        client=client,
        username=username,
        permission_codes=["system:role:read"],
        db=db,
    )
    permission = db.exec(
        select(Permission).where(Permission.code == "system:role:read")
    ).one()
    permission.is_active = False
    db.add(permission)
    db.commit()
    try:
        assert (
            client.get(f"{settings.API_V1_STR}/roles/", headers=headers).status_code
            == 403
        )
    finally:
        permission.is_active = True
        db.add(permission)
        db.commit()


def test_superuser_bypasses_permission_check(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    assert (
        client.get(
            f"{settings.API_V1_STR}/roles/", headers=superuser_token_headers
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"{settings.API_V1_STR}/permissions/", headers=superuser_token_headers
        ).status_code
        == 200
    )


def test_user_without_permission_gets_403(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/roles/", headers=normal_user_token_headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_requires_both_permissions_when_multiple_requested(
    client: TestClient, db: Session
) -> None:
    from app.core.authorization import has_all_permissions
    from app.crud import user as user_crud

    username = random_lower_string()[:20]
    authentication_token_from_username(
        client=client,
        username=username,
        permission_codes=["system:role:read"],
        db=db,
    )
    user = user_crud.get_user_by_username(session=db, username=username)
    assert user is not None
    assert has_all_permissions(session=db, user=user, codes=["system:role:read"])
    assert not has_all_permissions(
        session=db,
        user=user,
        codes=["system:role:read", "system:role:update"],
    )


def test_unknown_role_is_not_granted_permissions(db: Session) -> None:
    from app.core.authorization import get_role_permissions

    assert get_role_permissions(session=db, role_ids=[]) == []
