from collections.abc import Sequence
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime
from .link import RolePermissionLink

if TYPE_CHECKING:
    from .role import Role


class PermissionOrigin(str, Enum):
    system = "system"  # 由代码注册表声明，保护后端接口
    custom = "custom"  # 管理员在后台创建，仅用于 UI 控制


# Shared properties
class PermissionBase(SQLModel):
    code: str = Field(
        min_length=3,
        max_length=100,
        unique=True,
        index=True,
        description="稳定的三段式权限码，格式为 <domain>:<resource>:<action>",
    )
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None)
    menu_id: int | None = Field(default=None, index=True)


# Properties to receive on creation (custom permissions only)
class PermissionCreate(PermissionBase):
    pass


# Properties to receive on update (display metadata only)
class PermissionUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None)
    menu_id: int | None = Field(default=None)


# Database model, table name is explicit so Python class renames do not touch the schema
class Permission(PermissionBase, table=True):
    __tablename__ = "permission"
    id: int | None = Field(default=None, primary_key=True)
    origin: PermissionOrigin = Field(default=PermissionOrigin.system, index=True)
    is_active: bool = Field(default=True, index=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    roles: list["Role"] = Relationship(
        back_populates="permissions", link_model=RolePermissionLink
    )


# Properties to return via API
class PermissionPublic(PermissionBase):
    id: int
    origin: PermissionOrigin
    is_active: bool
    created_at: datetime
    updated_at: datetime
    menu_title: str | None = Field(default=None)


class PermissionsPublic(SQLModel):
    data: Sequence[PermissionPublic]
    total: int


class PermissionOption(SQLModel):
    """Lightweight permission entry for selector controls."""

    id: int
    code: str
    title: str
    origin: PermissionOrigin
    menu_id: int | None = None
    menu_title: str | None = None
