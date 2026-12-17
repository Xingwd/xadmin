from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, select

from app.crud.common import paginate_model, quick_search_clause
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
    *, session: Session, role: Role, permission_ids: Sequence[UUID]
) -> Role:
    permissions = [
        permission
        for permission_id in permission_ids
        if (permission := session.get(Permission, permission_id)) is not None
    ]
    role.permissions = permissions
    session.add(role)
    session.commit()
    session.refresh(role)
    return role


def set_user_roles(*, session: Session, user: User, role_ids: Sequence[UUID]) -> User:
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
    pagination: PaginationParams,
    order_by: str,
    order_direction: OrderDirection,
    quick_search: str | None = None,
) -> RolesPublic:
    where_clause = quick_search_clause([col(Role.name), col(Role.code)], quick_search)
    roles, count = paginate_model(
        session=session,
        model=Role,
        where_clause=where_clause,
        order_by=order_by,
        order_direction=order_direction,
        pagination=pagination,
    )
    return RolesPublic(
        data=[RolePublic.model_validate(role) for role in roles], count=count
    )


def get_role_by_name(*, session: Session, name: str) -> Role | None:
    statement = select(Role).where(col(Role.name) == name)
    return session.exec(statement).first()


def get_role_by_code(*, session: Session, code: str) -> Role | None:
    statement = select(Role).where(col(Role.code) == code)
    return session.exec(statement).first()
