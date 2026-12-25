import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlmodel import Session, col, func, select, update

from app.core.permissions import SYSTEM_PERMISSION_CODES, SYSTEM_PERMISSIONS
from app.crud.common import handle_quick_search
from app.models import Menu, Permission, PermissionOrigin
from app.models.query import OrderDirection


def clear_menu_grouping(*, session: Session, menu_id: uuid.UUID) -> None:
    """Detach permissions grouped under a menu that is being deleted."""
    session.exec(
        update(Permission)
        .where(col(Permission.menu_id) == menu_id)
        .values(menu_id=None)
    )


def get_active_permissions(*, session: Session) -> Sequence[Permission]:
    statement = (
        select(Permission)
        .where(col(Permission.is_active).is_(True))
        .order_by(col(Permission.origin), col(Permission.code))
    )
    return session.exec(statement).all()


def get_permission_catalog(
    *,
    session: Session,
    skip: int,
    limit: int,
    order_by: str,
    order_direction: OrderDirection,
    quick_search: str | None,
    origin: PermissionOrigin | None,
    active_only: bool,
) -> tuple[Sequence[Permission], int]:
    """Return one page of the permission catalog with its total count."""
    where_clause = list(
        handle_quick_search(Permission, quick_search, ["code", "title", "description"])
    )
    if origin is not None:
        where_clause.append(col(Permission.origin) == origin)
    if active_only:
        where_clause.append(col(Permission.is_active).is_(True))

    total_statement = select(func.count()).select_from(Permission).where(*where_clause)
    total = session.exec(total_statement).one()

    order_column = getattr(Permission, order_by)
    statement = (
        select(Permission)
        .where(*where_clause)
        .order_by(
            order_column.desc()
            if order_direction == OrderDirection.desc
            else order_column.asc()
        )
        .offset(skip)
        .limit(limit)
    )
    return session.exec(statement).all(), total


def get_permission_by_code(*, session: Session, code: str) -> Permission | None:
    statement = select(Permission).where(col(Permission.code) == code)
    return session.exec(statement).first()


def get_permission_by_id(*, session: Session, id: uuid.UUID) -> Permission | None:
    return session.get(Permission, id)


def create_custom_permission(
    *,
    session: Session,
    code: str,
    title: str,
    description: str | None,
    menu_id: uuid.UUID | None,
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
    permission.updated_at = datetime.now(UTC)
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
