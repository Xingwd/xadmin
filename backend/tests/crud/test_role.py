from sqlmodel import Session, select

from app.core.authorization import get_user_permissions, has_permission
from app.crud import role as crud
from app.models.permission import Permission
from app.models.query import OrderDirection, PaginationParams
from app.models.role import RoleCreate, RoleStatus, RoleUpdate
from tests.utils.role import create_role_with_codes
from tests.utils.user import create_random_user
from tests.utils.utils import random_lower_string


def test_create_role_with_defaults(db: Session) -> None:
    name = random_lower_string()
    role = crud.create_role(
        session=db, role_create=RoleCreate(name=name, code=random_lower_string())
    )

    assert role.name == name
    assert role.status == RoleStatus.enabled
    assert role.permissions == []


def test_set_role_permissions_replaces_grants(db: Session) -> None:
    first = create_role_with_codes(db, ["system:user:read"])
    assert first.id is not None
    second = db.exec(
        select(Permission).where(Permission.code == "system:role:read")
    ).one()

    updated = crud.set_role_permissions(
        session=db, role=first, permission_ids=[second.id or 0]
    )

    assert [permission.code for permission in updated.permissions] == [
        "system:role:read"
    ]


def test_update_role_does_not_touch_grants(db: Session) -> None:
    role = create_role_with_codes(db, ["system:user:read"])

    updated = crud.update_role(
        session=db,
        db_role=role,
        role_update=RoleUpdate(name="renamed", status=RoleStatus.disabled),
    )

    assert updated.name == "renamed"
    # 修改属性不应清空已有授权
    assert [permission.code for permission in updated.permissions] == [
        "system:user:read"
    ]


def test_disabled_role_revokes_permissions(db: Session) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    user = create_random_user(db)
    assert role.id is not None and user.id is not None
    crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    db.refresh(user)
    assert get_user_permissions(session=db, user=user) == ["system:user:read"]

    crud.update_role(
        session=db, db_role=role, role_update=RoleUpdate(status=RoleStatus.disabled)
    )
    db.refresh(user)

    assert get_user_permissions(session=db, user=user) == []
    assert has_permission(session=db, user=user, code="system:user:read") is False


def test_set_user_roles_replaces_membership(db: Session) -> None:
    reader = create_role_with_codes(db, ["system:user:read"])
    writer = create_role_with_codes(db, ["system:role:read"])
    user = create_random_user(db)
    assert reader.id is not None and writer.id is not None

    crud.set_user_roles(session=db, user=user, role_ids=[reader.id])
    db.refresh(user)
    assert sorted(get_user_permissions(session=db, user=user)) == ["system:user:read"]

    crud.set_user_roles(session=db, user=user, role_ids=[writer.id])
    db.refresh(user)
    assert get_user_permissions(session=db, user=user) == ["system:role:read"]


def test_superuser_has_wildcard_permission(db: Session) -> None:
    user = create_random_user(db, is_superuser=True)
    assert get_user_permissions(session=db, user=user) == ["*"]
    assert has_permission(session=db, user=user, code="anything:at:all") is True


def test_delete_role_removes_membership(db: Session) -> None:
    role = create_role_with_codes(db, ["system:user:read"])
    user = create_random_user(db)
    assert role.id is not None
    crud.set_user_roles(session=db, user=user, role_ids=[role.id])

    crud.delete_role(session=db, role=role)

    db.refresh(user)
    assert user.roles == []
    db.expire_all()
    assert db.get(type(role), role.id) is None


def test_get_roles_with_quick_search_order_and_pagination(db: Session) -> None:
    prefix = random_lower_string()[:12]
    names = [f"{prefix}_a", f"{prefix}_b", f"{prefix}_c"]
    for name in names:
        crud.create_role(
            session=db,
            role_create=RoleCreate(name=name, code=random_lower_string()),
        )

    result = crud.get_roles(
        session=db,
        pagination=PaginationParams(skip=1, limit=2),
        order_by="name",
        order_direction=OrderDirection.asc,
        quick_search=prefix,
    )

    assert result.total == 3
    assert [role.name for role in result.data] == names[:2]


def test_get_roles_desc_order_second_page(db: Session) -> None:
    prefix = random_lower_string()[:12]
    names = [f"{prefix}_a", f"{prefix}_b", f"{prefix}_c"]
    for name in names:
        crud.create_role(
            session=db,
            role_create=RoleCreate(name=name, code=random_lower_string()),
        )

    result = crud.get_roles(
        session=db,
        pagination=PaginationParams(skip=2, limit=1),
        order_by="name",
        order_direction=OrderDirection.desc,
        quick_search=prefix,
    )

    assert result.total == 3
    assert [role.name for role in result.data] == [names[1]]
