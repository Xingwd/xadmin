import uuid
from collections.abc import Sequence

from sqlmodel import Session, col, select

from app.models.link import RoleGrantLink
from app.models.permission import Permission
from app.models.role import Role, RoleStatus
from app.models.user import User

ALL_PERMISSIONS = "*"


def is_superuser(user: User) -> bool:
    """The single place that reads the superuser flag for authorization.

    Any superuser bypass must go through ``get_user_permissions`` or this
    helper; callers should not read ``user.is_superuser`` for access decisions.
    """
    return bool(user.is_superuser)


def get_role_permissions(
    *, session: Session, role_ids: Sequence[uuid.UUID]
) -> Sequence[str]:
    if not role_ids:
        return []
    enabled_role_ids = session.exec(
        select(Role.id).where(
            col(Role.id).in_(role_ids),
            col(Role.status) == RoleStatus.enabled,
        )
    ).all()
    if not enabled_role_ids:
        return []
    statement = select(Permission.code).where(
        col(Permission.id).in_(
            select(RoleGrantLink.permission_id).where(
                col(RoleGrantLink.role_id).in_(enabled_role_ids)
            )
        ),
        col(Permission.is_active).is_(True),
    )
    return list(session.exec(statement).all())


def get_user_permissions(*, session: Session, user: User) -> list[str]:
    """Resolve the effective permission codes of a user.

    This is the only place that turns the superuser flag into a wildcard
    grant. Disabling a role or deactivating a permission removes access
    immediately.
    """
    if is_superuser(user):
        return [ALL_PERMISSIONS]
    return list(
        get_role_permissions(
            session=session,
            role_ids=[role.id for role in user.roles if role.id is not None],
        )
    )


def has_all_permissions(*, session: Session, user: User, codes: Sequence[str]) -> bool:
    permissions = set(get_user_permissions(session=session, user=user))
    if ALL_PERMISSIONS in permissions:
        return True
    return set(codes).issubset(permissions)


def has_any_permission(*, session: Session, user: User, codes: Sequence[str]) -> bool:
    permissions = set(get_user_permissions(session=session, user=user))
    if ALL_PERMISSIONS in permissions:
        return True
    return not set(codes).isdisjoint(permissions)


def has_permission(*, session: Session, user: User, code: str) -> bool:
    return has_all_permissions(session=session, user=user, codes=[code])
