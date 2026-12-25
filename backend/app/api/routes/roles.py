import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import SQLModel

from app.api.common import check_order_field
from app.api.deps import SessionDep, require_permission
from app.core.permissions import PermissionCode
from app.crud import permission as permission_crud
from app.crud import role as crud
from app.models import Message
from app.models.query import OrderDirection
from app.models.role import (
    Role,
    RoleCreate,
    RolePermissionsUpdate,
    RolePublic,
    RolesPublic,
    RoleUpdate,
)

router = APIRouter()


class RoleBatchDelete(SQLModel):
    ids: Sequence[uuid.UUID] = []


@router.get(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_ROLE_READ.value))],
    response_model=RolesPublic,
)
def read_roles(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    order_by: str | None = Query(None),
    order_direction: OrderDirection = Query(OrderDirection.desc),
    quick_search: str | None = Query(None, description="Quick search"),
) -> RolesPublic:
    """Read roles with quick search, sorting and offset pagination."""
    check_order_field(Role, order_by)
    return crud.get_roles(
        session=session,
        skip=skip,
        limit=limit,
        order_by=order_by or "created_at",
        order_direction=order_direction,
        quick_search=quick_search,
    )


@router.get(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_ROLE_READ.value))],
    response_model=RolePublic,
)
def read_role(session: SessionDep, id: uuid.UUID) -> RolePublic:
    """Read a role by id."""
    role = session.get(Role, id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    return RolePublic.model_validate(role)


@router.post(
    "/",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_ROLE_CREATE.value))],
    response_model=RolePublic,
    status_code=201,
)
def create_role(*, session: SessionDep, role_in: RoleCreate) -> RolePublic:
    """Create a role."""
    if crud.get_role_by_code(session=session, code=role_in.code):
        raise HTTPException(status_code=409, detail="Role code already exists")
    if crud.get_role_by_name(session=session, name=role_in.name):
        raise HTTPException(status_code=409, detail="Role name already exists")
    role = crud.create_role(session=session, role_create=role_in)
    return RolePublic.model_validate(role)


@router.put(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_ROLE_UPDATE.value))],
    response_model=RolePublic,
)
def update_role(
    *, session: SessionDep, id: uuid.UUID, role_in: RoleUpdate
) -> RolePublic:
    """Update role attributes. Grants are managed through /{id}/permissions."""
    role = session.get(Role, id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role_in.code:
        existing = crud.get_role_by_code(session=session, code=role_in.code)
        if existing and existing.id != id:
            raise HTTPException(status_code=409, detail="Role code already exists")
    if role_in.name:
        existing_by_name = crud.get_role_by_name(session=session, name=role_in.name)
        if existing_by_name and existing_by_name.id != id:
            raise HTTPException(status_code=409, detail="Role name already exists")

    role = crud.update_role(session=session, db_role=role, role_update=role_in)
    return RolePublic.model_validate(role)


@router.delete(
    "/{id}",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_ROLE_DELETE.value))],
    response_model=Message,
)
def delete_role(session: SessionDep, id: uuid.UUID) -> Message:
    """Delete a role."""
    role = session.get(Role, id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    crud.delete_role(session=session, role=role)
    return Message(message="Role deleted successfully")


@router.post(
    "/batch-delete",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_ROLE_DELETE.value))],
    response_model=Message,
)
def delete_roles_batch(*, session: SessionDep, body: RoleBatchDelete) -> Message:
    """Delete several roles in one request."""
    for role_id in body.ids:
        role = session.get(Role, role_id)
        if role is not None:
            crud.delete_role(session=session, role=role)
    return Message(message="Roles deleted successfully")


@router.put(
    "/{id}/permissions",
    dependencies=[Depends(require_permission(PermissionCode.SYSTEM_ROLE_UPDATE.value))],
    response_model=Message,
)
def replace_role_permissions(
    *, session: SessionDep, id: uuid.UUID, body: RolePermissionsUpdate
) -> Message:
    """Replace the permission set granted to a role."""
    role = session.get(Role, id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    missing = [
        permission_id
        for permission_id in body.permission_ids
        if permission_crud.get_permission_by_id(session=session, id=permission_id)
        is None
    ]
    if missing:
        raise HTTPException(status_code=400, detail="Permission not found")
    crud.set_role_permissions(
        session=session, role=role, permission_ids=body.permission_ids
    )
    return Message(message="Role permissions updated successfully")
