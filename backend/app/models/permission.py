from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlmodel import Field, Relationship, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime
from .link import RoleGrantLink

if TYPE_CHECKING:
    from .role import Role


class PermissionOrigin(StrEnum):
    system = "system"  # 由代码注册表声明，保护后端接口
    custom = "custom"  # 管理员在后台创建，仅用于 UI 控制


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
    menu_id: UUID | None = Field(default=None, index=True)


class PermissionCreate(SQLModel):
    code: str = Field(min_length=3, max_length=100)
    title: str = Field(min_length=1, max_length=100)
    description: str | None = None
    menu_id: UUID | None = None


class PermissionUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None)
    menu_id: UUID | None = Field(default=None)


class Permission(PermissionBase, table=True):
    __tablename__ = "permission"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    origin: PermissionOrigin = Field(default=PermissionOrigin.system, index=True)
    is_active: bool = Field(default=True, index=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    roles: list[Role] = Relationship(
        back_populates="permissions", link_model=RoleGrantLink
    )


class PermissionPublic(PermissionBase):
    id: UUID
    origin: PermissionOrigin
    is_active: bool
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    menu_title: str | None = Field(default=None)


class PermissionsPublic(SQLModel):
    data: list[PermissionPublic]
    count: int


class PermissionOption(SQLModel):
    id: UUID
    code: str
    title: str
    origin: PermissionOrigin
    menu_id: UUID | None = None
    menu_title: str | None = None
