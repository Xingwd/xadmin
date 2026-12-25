from datetime import UTC, datetime
from typing import Annotated

from sqlmodel import Field


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


TableRecordCreatedDateTime = Annotated[
    datetime, Field(default_factory=get_datetime_utc)
]
TableRecordUpdatedDateTime = Annotated[
    datetime, Field(default_factory=get_datetime_utc)
]
