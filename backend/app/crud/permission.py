from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import Session, col, select, update

from app.crud.common import escape_like, paginate_model
from app.models.permission import Permission, PermissionOrigin
from app.models.query import OrderDirection, PaginationParams

# Imported lazily in functions that touch Menu/Permission tables to avoid a
# circular import with app.core.db during startup.


def clear_menu_grouping(*, session: Session, menu_id: UUID) -> None:
    """Detach permissions grouped under a menu that is being deleted."""
    session.exec(
        update(Permission)
        .where(col(Permission.menu_id) == menu_id)
        .values(menu_id=None)
    )


def get_permission_by_code(*, session: Session, code: str) -> Permission | None:
    statement = select(Permission).where(col(Permission.code) == code)
    return session.exec(statement).first()


def get_permission_by_id(*, session: Session, id: UUID) -> Permission | None:
    return session.get(Permission, id)


def create_custom_permission(
    *,
    session: Session,
    code: str,
    title: str,
    description: str | None,
    menu_id: UUID | None,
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
    permission.sqlmodel_update(data)
    session.add(permission)
    session.commit()
    session.refresh(permission)
    return permission


def delete_custom_permission(*, session: Session, permission: Permission) -> None:
    session.delete(permission)
    session.commit()


def get_permissions(
    *,
    session: Session,
    pagination: PaginationParams,
    origin: PermissionOrigin | None = None,
    active_only: bool = True,
    quick_search: str | None = None,
    order_by: str = "code",
    order_direction: OrderDirection = OrderDirection.asc,
) -> tuple[Sequence[Permission], int]:
    where_clause: list[ColumnElement[bool]] = []
    if active_only:
        where_clause.append(col(Permission.is_active).is_(True))
    if origin is not None:
        where_clause.append(col(Permission.origin) == origin)
    if quick_search:
        keyword = f"%{escape_like(quick_search)}%"
        where_clause.append(
            col(Permission.code).ilike(keyword, escape="\\")
            | col(Permission.title).ilike(keyword, escape="\\")
            | col(Permission.description).ilike(keyword, escape="\\")
        )
    return paginate_model(
        session=session,
        model=Permission,
        where_clause=where_clause,
        order_by=order_by,
        order_direction=order_direction,
        pagination=pagination,
    )


def get_active_permissions(*, session: Session) -> Sequence[Permission]:
    statement = (
        select(Permission)
        .where(col(Permission.is_active).is_(True))
        .order_by(col(Permission.origin), col(Permission.code))
    )
    return session.exec(statement).all()


def sync_system_permissions(*, session: Session) -> None:
    """Upsert the code-defined permission catalog into the database.

    Existing rows keep their display metadata so administrators can customize
    titles without the next startup overwriting them. Removed system
    permissions are deactivated rather than deleted so existing role grants are
    preserved.
    """
    from app.core.permissions import SYSTEM_PERMISSION_CODES, SYSTEM_PERMISSIONS
    from app.models.menu import Menu

    menu_ids = {menu.code: menu.id for menu in session.exec(select(Menu)).all()}
    existing = {
        permission.code: permission
        for permission in session.exec(
            select(Permission).where(col(Permission.origin) == PermissionOrigin.system)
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
