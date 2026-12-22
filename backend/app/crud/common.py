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
    tiebreaker: str | None = None,
) -> tuple[Sequence[ModelT], int]:
    """Return one page of ``model`` rows plus the total count.

    ``tiebreaker`` adds a stable secondary sort key so rows sharing the same
    ``order_by`` value do not shuffle between offset pages.
    """
    count = session.exec(
        select(func.count()).select_from(model).where(*where_clause)
    ).one()
    order_column = getattr(model, order_by)
    order_clauses = [
        order_column.desc()
        if order_direction == OrderDirection.desc
        else order_column.asc()
    ]
    if tiebreaker is not None:
        tiebreaker_column = getattr(model, tiebreaker)
        order_clauses.append(
            tiebreaker_column.desc()
            if order_direction == OrderDirection.desc
            else tiebreaker_column.asc()
        )
    statement = (
        select(model)
        .where(*where_clause)
        .order_by(*order_clauses)
        .offset(pagination.skip)
        .limit(pagination.limit)
    )
    return session.exec(statement).all(), count


def escape_like(value: str) -> str:
    """Escape LIKE wildcards so user input matches literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def quick_search_clause(
    columns: Sequence[Any], quick_search: str | None
) -> list[ColumnElement[bool]]:
    """Build an OR-ilike clause across the given columns.

    Wildcards in the user-supplied keyword are escaped so ``%`` and ``_`` match
    literally rather than acting as LIKE wildcards.
    """
    if not quick_search:
        return []
    keyword = f"%{escape_like(quick_search)}%"
    return [or_(*[column.ilike(keyword, escape="\\") for column in columns])]
