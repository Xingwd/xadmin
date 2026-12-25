import uuid
from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum

from sqlmodel import Field, Relationship, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime


class MenuItemType(StrEnum):
    tab = "tab"  # 注册为前端路由并渲染组件
    iframe = "iframe"  # 内嵌页面
    link = "link"  # 站外链接


class MenuBase(SQLModel):
    parent_id: uuid.UUID | None = Field(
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
    visibility_permission_id: uuid.UUID | None = Field(
        default=None,
        foreign_key="permission.id",
        ondelete="RESTRICT",
        index=True,
        description="可见性门槛。为空时对全部已登录用户可见",
    )


class MenuCreate(MenuBase):
    pass


class MenuUpdate(SQLModel):
    parent_id: uuid.UUID | None = Field(default=None)
    code: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=100)
    path: str | None = Field(default=None)
    icon: str | None = Field(default=None)
    menu_item_type: MenuItemType | None = Field(default=None)
    url: str | None = Field(default=None)
    component: str | None = Field(default=None)
    remark: str | None = Field(default=None)
    cache: bool | None = Field(default=None)
    weight: int | None = Field(default=None)
    status: bool | None = Field(default=None)
    visibility_permission_id: uuid.UUID | None = Field(default=None)


class Menu(MenuBase, table=True):
    __tablename__ = "menu"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    parent: Menu = Relationship(
        back_populates="children", sa_relationship_kwargs={"remote_side": "[Menu.id]"}
    )
    children: list[Menu] = Relationship(
        back_populates="parent",
        sa_relationship_kwargs={
            "order_by": "Menu.weight.desc()",
            "cascade": "save-update, merge",
        },
    )


class MenuTreePublic(MenuBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    children: Sequence[MenuTreePublic] | None = Field(default=None)


class MenuTreesPublic(SQLModel):
    data: Sequence[MenuTreePublic]


class MenuOption(SQLModel):
    id: uuid.UUID
    code: str
    title: str
    parent_id: uuid.UUID | None = None


class UserMenuTreePublic(MenuBase):
    id: uuid.UUID
    children: Sequence[UserMenuTreePublic] = Field(default=[])
