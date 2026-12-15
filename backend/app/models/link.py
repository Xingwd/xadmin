from sqlmodel import Field, SQLModel


class RolePermissionLink(SQLModel, table=True):
    role_id: int = Field(foreign_key="role.id", primary_key=True, ondelete="CASCADE")
    permission_id: int = Field(
        foreign_key="permission.id", primary_key=True, ondelete="CASCADE"
    )


class UserRoleLink(SQLModel, table=True):
    user_id: int = Field(foreign_key="user.id", primary_key=True, ondelete="CASCADE")
    role_id: int = Field(foreign_key="role.id", primary_key=True, ondelete="CASCADE")
