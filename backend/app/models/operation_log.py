from datetime import datetime
from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel, text

from .common import get_datetime_utc


class OperationLogBase(SQLModel):
    """Audit record of one authenticated write request.

    ``user_email`` is a snapshot taken when the request was authenticated, not
    a foreign key: the log stays traceable after the user is deleted or
    renamed. ``user_id`` is kept as a plain nullable UUID (also no foreign key)
    so per-user dashboards can still aggregate across email changes.
    """

    user_id: UUID | None = Field(default=None, index=True)
    user_email: str | None = Field(default=None, index=True, max_length=255)
    permission_code: str | None = Field(default=None, index=True)
    menu_code: str | None = Field(default=None, index=True)
    title: str | None = Field(default=None, index=True)
    request_method: str | None = Field(default=None)
    request_path: str | None = Field(default=None)
    request_query_params: str | None = Field(default=None)
    response_status_code: int | None = Field(default=None)


class OperationLogCreate(OperationLogBase):
    pass


class OperationLog(OperationLogBase, table=True):
    __tablename__ = "operation_log"
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_column_kwargs={"server_default": text("CURRENT_TIMESTAMP")},
        index=True,
    )


class OperationLogPublic(OperationLogBase):
    id: UUID
    created_at: datetime


class OperationLogsPublic(SQLModel):
    data: list[OperationLogPublic]
    count: int
