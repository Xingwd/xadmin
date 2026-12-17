from datetime import UTC, datetime
from typing import Annotated

from sqlmodel import Field, SQLModel, text


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


TableRecordCreatedDateTime = Annotated[
    datetime,
    Field(
        default_factory=get_datetime_utc,
        sa_column_kwargs={"server_default": text("CURRENT_TIMESTAMP")},
    ),
]

TableRecordUpdatedDateTime = Annotated[
    datetime,
    Field(
        default_factory=get_datetime_utc,
        sa_column_kwargs={
            "server_default": text("CURRENT_TIMESTAMP"),
            "onupdate": get_datetime_utc,
        },
    ),
]


class Message(SQLModel):
    message: str
