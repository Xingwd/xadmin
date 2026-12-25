import uuid
from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime
from .link import RoleGrantLink, UserRoleLink

if TYPE_CHECKING:
    from .permission import Permission
    from .user import User


class RoleStatus(StrEnum):
    enabled = "enabled"
    disabled = "disabled"


class RoleBase(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=100, unique=True, index=True)
    description: str | None = Field(default=None)
    status: RoleStatus = Field(default=RoleStatus.enabled, index=True)
    sort: int = Field(default=0)


class RoleCreate(RoleBase):
    pass


class RoleUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None)
    status: RoleStatus | None = Field(default=None)
    sort: int | None = Field(default=None)


class RolePermissionsUpdate(SQLModel):
    permission_ids: Sequence[uuid.UUID] = Field(default=[])


class Role(RoleBase, table=True):
    __tablename__ = "role"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    permissions: list[Permission] = Relationship(
        back_populates="roles", link_model=RoleGrantLink
    )
    users: list[User] = Relationship(back_populates="roles", link_model=UserRoleLink)


class GrantedPermission(SQLModel):
    id: uuid.UUID
    code: str
    title: str


class RoleUser(SQLModel):
    id: uuid.UUID
    username: str


class RolePublic(RoleBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    permissions: Sequence[GrantedPermission] | None = Field(default=None)
    users: Sequence[RoleUser] | None = Field(default=None)


class RolesPublic(SQLModel):
    data: Sequence[RolePublic]
    count: int
