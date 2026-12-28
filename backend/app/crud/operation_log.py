import uuid
from collections.abc import Sequence

from sqlmodel import Session, col, delete, func, select

from app.crud.common import handle_quick_search
from app.models import (
    OperationLog,
    OperationLogCreate,
    OperationLogPublic,
    OperationLogsPublic,
)
from app.models.query import OrderDirection


def create_operation_log(
    *, session: Session, operation_log_create: OperationLogCreate
) -> OperationLog:
    db_obj = OperationLog.model_validate(operation_log_create)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def get_operation_logs(
    *,
    session: Session,
    skip: int,
    limit: int,
    order_by: str,
    order_direction: OrderDirection,
    quick_search: str | None,
    username: str | None = None,
    request_method: str | None = None,
    response_status_code: int | None = None,
    status_class: str | None = None,
    user_id: uuid.UUID | None = None,
) -> OperationLogsPublic:
    where_clause = list(
        handle_quick_search(
            OperationLog,
            quick_search,
            ["title", "username", "permission_code", "menu_code", "request_path"],
        )
    )
    if username:
        where_clause.append(col(OperationLog.username) == username)
    if request_method:
        where_clause.append(col(OperationLog.request_method) == request_method)
    if response_status_code is not None:
        where_clause.append(
            col(OperationLog.response_status_code) == response_status_code
        )
    if status_class is not None:
        start = int(status_class[0]) * 100
        where_clause.extend(
            [
                col(OperationLog.response_status_code) >= start,
                col(OperationLog.response_status_code) < start + 100,
            ]
        )
    if user_id is not None:
        where_clause.append(col(OperationLog.user_id) == user_id)

    total_statement = (
        select(func.count()).select_from(OperationLog).where(*where_clause)
    )
    total = session.exec(total_statement).one()

    order_column = getattr(OperationLog, order_by)
    statement = (
        select(OperationLog)
        .where(*where_clause)
        .order_by(
            order_column.desc()
            if order_direction == OrderDirection.desc
            else order_column.asc()
        )
        .offset(skip)
        .limit(limit)
    )
    logs = session.exec(statement).all()

    return OperationLogsPublic(
        data=[OperationLogPublic.model_validate(log) for log in logs], count=total
    )


def get_operation_log_by_id(*, session: Session, id: uuid.UUID) -> OperationLog | None:
    return session.get(OperationLog, id)


def get_user_operation_logs(
    *,
    session: Session,
    user_id: uuid.UUID,
    skip: int,
    limit: int,
    order_direction: OrderDirection = OrderDirection.desc,
) -> OperationLogsPublic:
    return get_operation_logs(
        session=session,
        skip=skip,
        limit=limit,
        order_by="created_at",
        order_direction=order_direction,
        quick_search=None,
        user_id=user_id,
    )


def delete_operation_log(*, session: Session, operation_log: OperationLog) -> None:
    session.delete(operation_log)
    session.commit()


def delete_operation_logs(*, session: Session, ids: Sequence[uuid.UUID]) -> None:
    session.exec(delete(OperationLog).where(col(OperationLog.id).in_(list(ids))))
    session.commit()
