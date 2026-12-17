from collections.abc import Sequence
from typing import Any

from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import Session, SQLModel, func, or_, select

from app.models.query import OrderDirection, PaginationParams


def paginate_model[ModelT: SQLModel](
    *,
    session: Session,
    model: type[ModelT],
    where_clause: Sequence[ColumnElement[bool]],
    order_by: str,
    order_direction: OrderDirection,
    pagination: PaginationParams,
) -> tuple[Sequence[ModelT], int]:
    """Return one page of ``model`` rows plus the total count."""
    count = session.exec(
        select(func.count()).select_from(model).where(*where_clause)
    ).one()
    order_column = getattr(model, order_by)
    statement = (
        select(model)
        .where(*where_clause)
        .order_by(
            order_column.desc()
            if order_direction == OrderDirection.desc
            else order_column.asc()
        )
        .offset(pagination.skip)
        .limit(pagination.limit)
    )
    return session.exec(statement).all(), count


def quick_search_clause(
    columns: Sequence[Any], quick_search: str | None
) -> list[ColumnElement[bool]]:
    """Build an OR-ilike clause across the given columns."""
    if not quick_search:
        return []
    keyword = f"%{quick_search}%"
    return [or_(*[column.ilike(keyword) for column in columns])]
