from sqlmodel import SQLModel


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token: identity only, never permissions
class TokenPayload(SQLModel):
    sub: str | None = None
