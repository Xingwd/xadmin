from enum import StrEnum

from fastapi import Query
from sqlmodel import SQLModel


class PaginationParams(SQLModel):
    skip: int = Query(0, ge=0, description="The number of items to skip")
    limit: int = Query(10, ge=1, le=1000, description="The number of items to return")


class OrderDirection(StrEnum):
    asc = "asc"
    desc = "desc"


class OrderParams(SQLModel):
    order_by: str | None = Query(None, description="The field to order by")
    order_direction: OrderDirection = Query(
        OrderDirection.desc, description="The order direction: 'asc' or 'desc'"
    )
