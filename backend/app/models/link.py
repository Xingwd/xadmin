import uuid

from sqlmodel import Field, SQLModel


class RoleGrantLink(SQLModel, table=True):
    """A Grant: a Role holds a Permission."""

    __tablename__ = "role_permission"
    role_id: uuid.UUID = Field(
        foreign_key="role.id", primary_key=True, ondelete="CASCADE"
    )
    permission_id: uuid.UUID = Field(
        foreign_key="permission.id", primary_key=True, ondelete="CASCADE"
    )


class UserRoleLink(SQLModel, table=True):
    """A User joins a Role."""

    __tablename__ = "user_role"
    user_id: uuid.UUID = Field(
        foreign_key="user.id", primary_key=True, ondelete="CASCADE"
    )
    role_id: uuid.UUID = Field(
        foreign_key="role.id", primary_key=True, ondelete="CASCADE"
    )
