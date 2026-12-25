from collections.abc import Sequence

from sqlalchemy import true
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import SQLModel, or_


def handle_quick_search(
    model_class: type[SQLModel],
    quick_search: str | None,
    fields: Sequence[str],
) -> Sequence[ColumnElement[bool]]:
    """Build an OR-of-LIKE filter for a free-text quick search."""
    if not quick_search:
        return [true()]
    clauses = [
        getattr(model_class, field).like(f"%{quick_search}%") for field in fields
    ]
    return [or_(*clauses)]
