from collections.abc import Sequence

from sqlmodel import Session, col, select

from app.crud import role as crud
from app.models.permission import Permission
from app.models.role import Role, RoleCreate
from tests.utils.utils import random_lower_string


def create_random_role(
    db: Session,
    permissions: Sequence[Permission] | None = None,
    name: str | None = None,
    code: str | None = None,
) -> Role:
    role_create = RoleCreate(
        name=name or random_lower_string(),
        code=code or random_lower_string(),
    )
    role = crud.create_role(session=db, role_create=role_create)
    if permissions:
        crud.set_role_permissions(
            session=db,
            role=role,
            permission_ids=[p.id for p in permissions],
        )
    return role


def create_role_with_codes(db: Session, codes: Sequence[str]) -> Role:
    permissions = list(
        db.exec(select(Permission).where(col(Permission.code).in_(list(codes)))).all()
    )
    assert len(permissions) == len(set(codes)), (
        f"missing permissions for {codes}: found {[p.code for p in permissions]}"
    )
    return create_random_role(db, permissions=permissions)
