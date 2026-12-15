from collections.abc import Sequence

from sqlmodel import Session, col, select

from app.core.permissions import SYSTEM_PERMISSION_CODES, SYSTEM_PERMISSIONS
from app.models.link import RolePermissionLink
from app.models.menu import Menu
from app.models.permission import Permission, PermissionOrigin
from app.models.role import Role, RoleStatus
from app.models.user import User


def get_role_permissions(*, session: Session, role_ids: Sequence[int]) -> Sequence[str]:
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
            select(RolePermissionLink.permission_id).where(
                col(RolePermissionLink.role_id).in_(enabled_role_ids)
            )
        ),
        col(Permission.is_active).is_(True),
    )
    return list(session.exec(statement).all())


def get_user_permissions(*, session: Session, user: User) -> Sequence[str]:
    """Resolve the effective permission codes of a user.

    Superusers bypass authorization entirely and are represented by the
    wildcard ``"*"``. Disabling a role or deactivating a permission removes
    access immediately.
    """
    if user.is_superuser:
        return ["*"]
    return get_role_permissions(
        session=session,
        role_ids=[role.id for role in user.roles if role.id is not None],
    )


def has_permission(*, session: Session, user: User, code: str) -> bool:
    if user.is_superuser:
        return True
    role_ids = [role.id for role in user.roles if role.id is not None]
    if not role_ids:
        return False
    enabled_role_ids = session.exec(
        select(Role.id).where(
            col(Role.id).in_(role_ids),
            col(Role.status) == RoleStatus.enabled,
        )
    ).all()
    if not enabled_role_ids:
        return False
    statement = (
        select(Permission.id)
        .where(
            col(Permission.code) == code,
            col(Permission.is_active).is_(True),
            col(Permission.id).in_(
                select(RolePermissionLink.permission_id).where(
                    col(RolePermissionLink.role_id).in_(enabled_role_ids)
                )
            ),
        )
        .limit(1)
    )
    return session.exec(statement).first() is not None


def get_active_permission_codes(*, session: Session) -> Sequence[str]:
    statement = select(Permission.code).where(col(Permission.is_active).is_(True))
    return list(session.exec(statement).all())


def get_permissions(*, session: Session) -> Sequence[Permission]:
    statement = select(Permission).order_by(
        col(Permission.origin), col(Permission.code)
    )
    return session.exec(statement).all()


def get_active_permissions(*, session: Session) -> Sequence[Permission]:
    statement = (
        select(Permission)
        .where(col(Permission.is_active).is_(True))
        .order_by(col(Permission.origin), col(Permission.code))
    )
    return session.exec(statement).all()


def get_permission_by_code(*, session: Session, code: str) -> Permission | None:
    statement = select(Permission).where(col(Permission.code) == code)
    return session.exec(statement).first()


def get_permission_by_id(*, session: Session, id: int) -> Permission | None:
    return session.get(Permission, id)


def create_custom_permission(
    *,
    session: Session,
    code: str,
    title: str,
    description: str | None,
    menu_id: int | None,
) -> Permission:
    permission = Permission.model_validate(
        {
            "code": code,
            "title": title,
            "description": description,
            "menu_id": menu_id,
            "origin": PermissionOrigin.custom,
            "is_active": True,
        }
    )
    session.add(permission)
    session.commit()
    session.refresh(permission)
    return permission


def update_permission_metadata(
    *, session: Session, permission: Permission, data: dict[str, object]
) -> Permission:
    """Patch display metadata, leaving fields absent from ``data`` untouched."""
    permission.sqlmodel_update(data)
    session.add(permission)
    session.commit()
    session.refresh(permission)
    return permission


def delete_custom_permission(*, session: Session, permission: Permission) -> None:
    session.delete(permission)
    session.commit()


def sync_system_permissions(*, session: Session) -> None:
    """Upsert the code-defined permission catalog into the database.

    Existing rows keep their display metadata so administrators can customize
    titles without the next startup overwriting them. Removed system
    permissions are deactivated rather than deleted so existing role grants and
    audit history are preserved.
    """
    menu_ids = {menu.code: menu.id for menu in session.exec(select(Menu)).all()}
    existing = {
        permission.code: permission
        for permission in session.exec(
            select(Permission).where(Permission.origin == PermissionOrigin.system)
        ).all()
    }

    for spec in SYSTEM_PERMISSIONS:
        permission = existing.get(spec.code.value)
        if permission is None:
            permission = Permission.model_validate(
                {
                    "code": spec.code.value,
                    "title": spec.title,
                    "description": spec.description,
                    "menu_id": (
                        menu_ids.get(spec.menu_code)
                        if spec.menu_code is not None
                        else None
                    ),
                    "origin": PermissionOrigin.system,
                    "is_active": True,
                }
            )
        else:
            permission.is_active = True
            if permission.menu_id is None and spec.menu_code is not None:
                permission.menu_id = menu_ids.get(spec.menu_code)
        session.add(permission)

    for code, permission in existing.items():
        if code not in SYSTEM_PERMISSION_CODES:
            permission.is_active = False
            session.add(permission)

    session.commit()


def menu_id_is_used_by_permission(*, session: Session, menu_id: int) -> bool:
    statement = select(Permission.id).where(col(Permission.menu_id) == menu_id).limit(1)
    return session.exec(statement).first() is not None
