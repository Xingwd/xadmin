from enum import StrEnum
from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime


class MenuItemType(StrEnum):
    tab = "tab"  # 注册为前端路由并渲染组件
    iframe = "iframe"  # 内嵌页面
    link = "link"  # 站外链接


class MenuBase(SQLModel):
    parent_id: UUID | None = Field(
        default=None, foreign_key="menu.id", ondelete="SET NULL", index=True
    )
    code: str = Field(
        min_length=1,
        max_length=100,
        unique=True,
        index=True,
        description="菜单的稳定标识，用于前端路由名与操作日志",
    )
    title: str = Field(min_length=1, max_length=100)
    path: str | None = Field(default=None)
    icon: str | None = Field(default=None)
    menu_item_type: MenuItemType | None = Field(default=None)
    url: str | None = Field(default=None)
    component: str | None = Field(default=None)
    remark: str | None = Field(default=None)
    cache: bool = Field(default=False)
    weight: int = Field(default=0)
    status: bool = Field(default=True, index=True)
    visibility_permission_id: UUID | None = Field(
        default=None,
        foreign_key="permission.id",
        ondelete="RESTRICT",
        index=True,
        description="可见性门槛。为空时对全部已登录用户可见",
    )


class MenuCreate(MenuBase):
    pass


class MenuUpdate(SQLModel):
    parent_id: UUID | None = None
    code: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=100)
    path: str | None = None
    icon: str | None = None
    menu_item_type: MenuItemType | None = None
    url: str | None = None
    component: str | None = None
    remark: str | None = None
    cache: bool | None = None
    weight: int | None = None
    status: bool | None = None
    visibility_permission_id: UUID | None = None


class Menu(MenuBase, table=True):
    __tablename__ = "menu"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime


class MenuTreePublic(MenuBase):
    id: UUID
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    children: list[MenuTreePublic] = Field(default_factory=list)


class MenuTreesPublic(SQLModel):
    data: list[MenuTreePublic]
    count: int


class MenuOption(SQLModel):
    id: UUID
    code: str
    title: str
    parent_id: UUID | None = None


class UserMenuTreePublic(MenuBase):
    id: UUID
    children: list[UserMenuTreePublic] = Field(default_factory=list)
