from sqlmodel import SQLModel

# for 'alembic autogenerate' support
from . import link, menu, operation_log, permission, role, security, user  # noqa


# Generic message
class Message(SQLModel):
    message: str
