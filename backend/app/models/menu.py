from collections.abc import Sequence
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime

if TYPE_CHECKING:
    pass


class MenuItemType(str, Enum):
    tab = "tab"  # 注册为前端路由并渲染组件
    iframe = "iframe"  # 内嵌页面
    link = "link"  # 站外链接


# Shared properties
class MenuBase(SQLModel):
    parent_id: int | None = Field(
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
    visibility_permission_id: int | None = Field(
        default=None,
        foreign_key="permission.id",
        ondelete="RESTRICT",
        index=True,
        description="可见性门槛。为空时对全部已登录用户可见",
    )


# Properties to receive on creation
class MenuCreate(MenuBase):
    pass


# Properties to receive on update, all are optional
class MenuUpdate(MenuBase):
    parent_id: int | None = Field(default=None)
    code: str | None = Field(default=None)  # type: ignore[assignment]
    title: str | None = Field(default=None)  # type: ignore[assignment]


# Database model, table name is explicit so Python class renames do not touch the schema
class Menu(MenuBase, table=True):
    __tablename__ = "menu"
    id: int | None = Field(default=None, primary_key=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    parent: "Menu" = Relationship(
        back_populates="children", sa_relationship_kwargs={"remote_side": "[Menu.id]"}
    )
    children: list["Menu"] = Relationship(
        back_populates="parent",
        sa_relationship_kwargs={
            "order_by": "Menu.weight.desc()",
            "cascade": "save-update, merge",
        },
    )


# Properties to return via API
class MenuTreePublic(MenuBase):
    id: int
    created_at: datetime
    updated_at: datetime
    children: Sequence["MenuTreePublic"] | None = Field(default=None)


class MenuTreesPublic(SQLModel):
    data: Sequence[MenuTreePublic]


class MenuOption(SQLModel):
    id: int
    code: str
    title: str
    parent_id: int | None = None


class UserMenuTreePublic(MenuBase):
    id: int
    children: Sequence["UserMenuTreePublic"] = Field(default=[])
