import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Annotated

from pydantic import EmailStr
from sqlmodel import Field, Relationship, SQLModel

from .common import get_datetime_utc
from .link import UserRoleLink
from .menu import UserMenuTreePublic

if TYPE_CHECKING:
    from .role import Role


UsernameField = Annotated[str, Field(min_length=2, max_length=50)]
PasswordField = Annotated[str, Field(min_length=8, max_length=128)]


class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    username: UsernameField = Field(unique=True, index=True)
    is_active: bool = Field(default=True, index=True)
    is_superuser: bool = Field(default=False, index=True)
    full_name: str | None = Field(default=None, max_length=255)
    nickname: str | None = Field(default=None, max_length=100)
    avatar: str | None = Field(default=None, max_length=500)
    mobile: str | None = Field(default=None, max_length=30)
    motto: str | None = Field(default=None, max_length=255)


class UserCreate(SQLModel):
    email: EmailStr = Field(max_length=255)
    username: str | None = Field(default=None, min_length=2, max_length=50)
    password: PasswordField
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)
    nickname: str | None = Field(default=None, max_length=100)
    avatar: str | None = Field(default=None, max_length=500)
    mobile: str | None = Field(default=None, max_length=30)
    motto: str | None = Field(default=None, max_length=255)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    username: str | None = Field(default=None, min_length=2, max_length=50)
    password: PasswordField
    full_name: str | None = Field(default=None, max_length=255)


class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    username: str | None = Field(default=None, min_length=2, max_length=50)
    is_active: bool | None = None
    is_superuser: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)
    nickname: str | None = Field(default=None, max_length=100)
    avatar: str | None = Field(default=None, max_length=500)
    mobile: str | None = Field(default=None, max_length=30)
    motto: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    full_name: str | None = Field(default=None, max_length=255)
    nickname: str | None = Field(default=None, max_length=100)
    avatar: str | None = Field(default=None, max_length=500)
    mobile: str | None = Field(default=None, max_length=30)
    motto: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class User(UserBase, table=True):
    __tablename__ = "user"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    items: list[Item] = Relationship(back_populates="owner", cascade_delete=True)
    roles: list[Role] = Relationship(back_populates="users", link_model=UserRoleLink)


class UserRole(SQLModel):
    id: uuid.UUID
    name: str
    code: str


class UserRolesUpdate(SQLModel):
    role_ids: Sequence[uuid.UUID] = Field(default=[])


class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None
    roles: Sequence[UserRole] | None = Field(default=None)


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


class UserMePublic(UserPublic):
    permissions: Sequence[str] = Field(default=[])
    menus: Sequence[UserMenuTreePublic] = Field(default=[])


class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


class ItemCreate(ItemBase):
    pass


class ItemUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


class Item(ItemBase, table=True):
    __tablename__ = "item"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="items")


class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int
