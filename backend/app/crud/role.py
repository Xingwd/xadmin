from collections.abc import Sequence
from datetime import datetime

from sqlmodel import Session, col, func, select

from app.crud.common import handle_search_params
from app.models.permission import Permission
from app.models.query import OrderDirection, PaginationParams
from app.models.role import (
    Role,
    RoleCreate,
    RolePublic,
    RolesPublic,
    RoleUpdate,
)
from app.models.user import User


def create_role(*, session: Session, role_create: RoleCreate) -> Role:
    db_role = Role.model_validate(role_create)
    session.add(db_role)
    session.commit()
    session.refresh(db_role)
    return db_role


def update_role(*, session: Session, db_role: Role, role_update: RoleUpdate) -> Role:
    db_role.sqlmodel_update(role_update.model_dump(exclude_unset=True))
    db_role.updated_at = datetime.now()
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
    *, session: Session, role: Role, permission_ids: Sequence[int]
) -> Role:
    permissions = [
        permission
        for id in permission_ids
        if (permission := session.get(Permission, id)) is not None
    ]
    role.permissions = permissions
    role.updated_at = datetime.now()
    session.add(role)
    session.commit()
    session.refresh(role)
    return role


def set_user_roles(*, session: Session, user: User, role_ids: Sequence[int]) -> User:
    roles = [role for id in role_ids if (role := session.get(Role, id)) is not None]
    user.roles = roles
    user.updated_at = datetime.now()
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def get_roles(
    *,
    session: Session,
    pagination: PaginationParams,
    order_by: str,
    order_direction: OrderDirection,
    quick_search: str,
) -> RolesPublic:
    where_clause = handle_search_params(Role, quick_search, ["name", "code"])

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
        .offset((pagination.skip - 1) * pagination.limit)
        .limit(pagination.limit)
    )
    roles = session.exec(statement).all()

    return RolesPublic(
        data=[RolePublic.model_validate(role) for role in roles], total=total
    )


def get_role_by_name(*, session: Session, name: str) -> Role | None:
    statement = select(Role).where(col(Role.name) == name)
    return session.exec(statement).first()


def get_role_by_code(*, session: Session, code: str) -> Role | None:
    statement = select(Role).where(col(Role.code) == code)
    return session.exec(statement).first()
