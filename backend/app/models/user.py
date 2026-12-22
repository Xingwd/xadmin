from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from pydantic import EmailStr
from sqlmodel import Field, Relationship, SQLModel

from .common import TableRecordCreatedDateTime, TableRecordUpdatedDateTime
from .link import UserRoleLink
from .menu import UserMenuTreePublic

if TYPE_CHECKING:
    from .role import Role


class UserSource(StrEnum):
    system = "system"
    signup = "signup"


class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = Field(default=True, index=True)
    is_superuser: bool = Field(default=False, index=True)
    full_name: str | None = Field(default=None, max_length=255)
    source: UserSource = Field(default=UserSource.system)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    is_superuser: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)
    source: UserSource | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class User(UserBase, table=True):
    __tablename__ = "user"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    hashed_password: str
    last_login_at: datetime | None = Field(default=None, index=True)
    created_at: TableRecordCreatedDateTime
    updated_at: TableRecordUpdatedDateTime
    roles: list[Role] = Relationship(back_populates="users", link_model=UserRoleLink)


class UserRole(SQLModel):
    id: UUID
    name: str
    code: str


class UserRolesUpdate(SQLModel):
    role_ids: list[UUID] = Field(default_factory=list)


class UserPublic(UserBase):
    id: UUID
    last_login_at: datetime | None = Field(default=None)
    created_at: datetime
    updated_at: datetime
    roles: list[UserRole] | None = Field(default=None)


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


class UserMePublic(UserPublic):
    permissions: list[str] = Field(default_factory=list)
    menus: list[UserMenuTreePublic] = Field(default_factory=list)


class UserBehaviorDay(SQLModel):
    date: date
    logins: int = 0
    operations: int = 0


class UserMenuCount(SQLModel):
    menu: str
    count: int = 0


class UserHome(SQLModel):
    logins_1w: int = 0
    previous_logins_1w: int = 0
    logins_1m: int = 0
    previous_logins_1m: int = 0
    operations_1w: int = 0
    previous_operations_1w: int = 0
    operations_1m: int = 0
    previous_operations_1m: int = 0
    behavior_1w: list[UserBehaviorDay] = Field(default_factory=list)
    behavior_1m: list[UserBehaviorDay] = Field(default_factory=list)
    menus: list[UserMenuCount] = Field(default_factory=list)
