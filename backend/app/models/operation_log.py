import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

from .common import get_datetime_utc


class OperationLogBase(SQLModel):
    user_id: uuid.UUID | None = Field(default=None, index=True)
    username: str | None = Field(default=None, max_length=100, index=True)
    permission_code: str | None = Field(default=None, max_length=100, index=True)
    menu_code: str | None = Field(default=None, max_length=100, index=True)
    title: str | None = Field(default=None, max_length=100, index=True)
    request_method: str | None = Field(default=None, max_length=10, index=True)
    request_path: str | None = Field(default=None, index=True)
    request_query_params: str | None = Field(default=None)
    response_status_code: int | None = Field(default=None, index=True)


class OperationLogCreate(OperationLogBase):
    pass


class OperationLog(OperationLogBase, table=True):
    __tablename__ = "operation_log"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        index=True,
    )


class OperationLogPublic(OperationLogBase):
    id: uuid.UUID
    created_at: datetime


class OperationLogsPublic(SQLModel):
    data: Sequence[OperationLogPublic]
    count: int
