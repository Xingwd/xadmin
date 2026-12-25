from collections.abc import Sequence

from sqlmodel import Session

from app.crud import role as crud
from app.models import Permission, Role, RoleCreate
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
            permission_ids=[p.id for p in permissions if p.id is not None],
        )
    return role


def create_role_with_codes(db: Session, codes: Sequence[str]) -> Role:
    from sqlmodel import select

    permissions = db.exec(
        select(Permission).where(Permission.code.in_(list(codes)))
    ).all()
    return create_random_role(db, permissions=permissions)
