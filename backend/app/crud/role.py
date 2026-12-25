import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlmodel import Session, col, func, select

from app.crud.common import handle_quick_search
from app.models import (
    Permission,
    Role,
    RoleCreate,
    RolePublic,
    RolesPublic,
    RoleUpdate,
    User,
)
from app.models.query import OrderDirection


def create_role(*, session: Session, role_create: RoleCreate) -> Role:
    db_role = Role.model_validate(role_create)
    session.add(db_role)
    session.commit()
    session.refresh(db_role)
    return db_role


def update_role(*, session: Session, db_role: Role, role_update: RoleUpdate) -> Role:
    db_role.sqlmodel_update(role_update.model_dump(exclude_unset=True))
    db_role.updated_at = datetime.now(UTC)
    session.add(db_role)
    session.commit()
    session.refresh(db_role)
    return db_role


def delete_role(*, session: Session, role: Role) -> None:
    role.permissions = []
    role.users = []
    session.delete(role)
    session.commit()


def set_role_permissions(
    *, session: Session, role: Role, permission_ids: Sequence[uuid.UUID]
) -> Role:
    permissions = [
        permission
        for permission_id in permission_ids
        if (permission := session.get(Permission, permission_id)) is not None
    ]
    role.permissions = permissions
    role.updated_at = datetime.now(UTC)
    session.add(role)
    session.commit()
    session.refresh(role)
    return role


def set_user_roles(
    *, session: Session, user: User, role_ids: Sequence[uuid.UUID]
) -> User:
    roles = [
        role for role_id in role_ids if (role := session.get(Role, role_id)) is not None
    ]
    user.roles = roles
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def get_roles(
    *,
    session: Session,
    skip: int,
    limit: int,
    order_by: str,
    order_direction: OrderDirection,
    quick_search: str | None,
) -> RolesPublic:
    where_clause = handle_quick_search(Role, quick_search, ["name", "code"])

    total_statement = select(func.count()).select_from(Role).where(*where_clause)
    total = session.exec(total_statement).one()

    order_column = getattr(Role, order_by)
    statement = (
        select(Role)
        .where(*where_clause)
        .order_by(
            order_column.desc()
            if order_direction == OrderDirection.desc
            else order_column.asc()
        )
        .offset(skip)
        .limit(limit)
    )
    roles = session.exec(statement).all()

    return RolesPublic(
        data=[RolePublic.model_validate(role) for role in roles], count=total
    )


def get_role_by_name(*, session: Session, name: str) -> Role | None:
    statement = select(Role).where(col(Role.name) == name)
    return session.exec(statement).first()


def get_role_by_code(*, session: Session, code: str) -> Role | None:
    statement = select(Role).where(col(Role.code) == code)
    return session.exec(statement).first()
