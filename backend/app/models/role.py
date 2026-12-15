from collections.abc import Sequence
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime
from .link import RolePermissionLink, UserRoleLink

if TYPE_CHECKING:
    from .permission import Permission
    from .user import User


class RoleStatus(str, Enum):
    enabled = "enabled"
    disabled = "disabled"


# Shared properties
class RoleBase(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=100, unique=True, index=True)
    description: str | None = Field(default=None)
    status: RoleStatus = Field(default=RoleStatus.enabled, index=True)
    sort: int = Field(default=0)


# Properties to receive on creation
class RoleCreate(RoleBase):
    pass


# Properties to receive on update
class RoleUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None)
    status: RoleStatus | None = Field(default=None)
    sort: int | None = Field(default=None)


class RolePermissionsUpdate(SQLModel):
    permission_ids: Sequence[int] = Field(default=[])


# Database model, table name is explicit so Python class renames do not touch the schema
class Role(RoleBase, table=True):
    __tablename__ = "role"
    id: int | None = Field(default=None, primary_key=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    permissions: list["Permission"] = Relationship(
        back_populates="roles", link_model=RolePermissionLink
    )
    users: list["User"] = Relationship(back_populates="roles", link_model=UserRoleLink)


class RolePermission(SQLModel):
    id: int
    code: str
    title: str


class RoleUser(SQLModel):
    id: int
    username: str


# Properties to return via API
class RolePublic(RoleBase):
    id: int
    created_at: datetime
    updated_at: datetime
    permissions: Sequence[RolePermission] | None = Field(default=None)
    users: Sequence[RoleUser] | None = Field(default=None)


class RolesPublic(SQLModel):
    data: Sequence[RolePublic]
    total: int
