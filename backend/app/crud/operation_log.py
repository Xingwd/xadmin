from datetime import datetime
from uuid import UUID

from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import Session, col

from app.core.db import engine
from app.crud.common import escape_like, paginate_model, quick_search_clause
from app.models.operation_log import (
    OperationLog,
    OperationLogCreate,
    OperationLogPublic,
    OperationLogsPublic,
)
from app.models.query import OrderDirection, PaginationParams


def _email_filter_clause(user_email: str) -> ColumnElement[bool]:
    """Case-insensitive substring match with LIKE wildcards escaped."""
    return col(OperationLog.user_email).ilike(
        f"%{escape_like(user_email)}%", escape="\\"
    )


def create_operation_log(operation_log_create: OperationLogCreate) -> OperationLog:
    """Persist one audit row in its own session.

    The request's session may be rolled back or closed by the time the
    middleware writes the log (or the acting user may just have been deleted),
    so the audit write must not share its transaction.
    """
    db_obj = OperationLog.model_validate(operation_log_create)
    with Session(engine) as session:
        session.add(db_obj)
        session.commit()
        session.refresh(db_obj)
        return db_obj


def delete_operation_log(*, session: Session, operation_log: OperationLog) -> None:
    session.delete(operation_log)
    session.commit()


def get_operation_logs(
    *,
    session: Session,
    pagination: PaginationParams,
    order_by: str,
    order_direction: OrderDirection,
    quick_search: str | None = None,
    user_email: str | None = None,
    created_at_from: datetime | None = None,
    created_at_to: datetime | None = None,
) -> OperationLogsPublic:
    where_clause: list[ColumnElement[bool]] = quick_search_clause(
        [
            col(OperationLog.title),
            col(OperationLog.permission_code),
            col(OperationLog.menu_code),
            col(OperationLog.user_email),
        ],
        quick_search,
    )
    if user_email:
        where_clause.append(_email_filter_clause(user_email))
    if created_at_from is not None:
        where_clause.append(col(OperationLog.created_at) >= created_at_from)
    if created_at_to is not None:
        where_clause.append(col(OperationLog.created_at) <= created_at_to)
    logs, count = paginate_model(
        session=session,
        model=OperationLog,
        where_clause=where_clause,
        order_by=order_by,
        order_direction=order_direction,
        pagination=pagination,
    )
    return OperationLogsPublic(
        data=[OperationLogPublic.model_validate(log) for log in logs],
        count=count,
    )


def get_user_operation_logs(
    *,
    session: Session,
    user_id: UUID,
    pagination: PaginationParams,
) -> OperationLogsPublic:
    """Return one page of a single user's own logs, newest first."""
    where_clause = [col(OperationLog.user_id) == user_id]
    logs, count = paginate_model(
        session=session,
        model=OperationLog,
        where_clause=where_clause,
        order_by="created_at",
        order_direction=OrderDirection.desc,
        pagination=pagination,
        tiebreaker="id",
    )
    return OperationLogsPublic(
        data=[OperationLogPublic.model_validate(log) for log in logs],
        count=count,
    )


def get_operation_log_by_id(*, session: Session, id: UUID) -> OperationLog | None:
    return session.get(OperationLog, id)
