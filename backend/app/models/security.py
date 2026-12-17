from sqlmodel import Field, SQLModel

from .common import Message

__all__ = ["Message", "NewPassword", "Token", "TokenPayload"]


class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token: identity only, never permissions
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)
