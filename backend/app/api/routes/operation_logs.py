import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.common import check_order_params
from app.api.deps import SessionDep, require_permission
from app.core.permissions import PermissionCode
from app.crud import operation_log as crud
from app.models.common import Message
from app.models.operation_log import (
    OperationLog,
    OperationLogPublic,
    OperationLogsPublic,
)
from app.models.query import OrderParams, PaginationParams

router = APIRouter()


def _get_or_404(*, session: SessionDep, id: uuid.UUID) -> OperationLog:
    operation_log = crud.get_operation_log_by_id(session=session, id=id)
    if operation_log is None:
        raise HTTPException(status_code=404, detail="Operation log not found")
    return operation_log


def _as_utc(value: datetime | None) -> datetime | None:
    """Normalize a query datetime to UTC; naive values are assumed UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


@router.get(
    "/",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_OPERATION_LOG_READ.value))
    ],
    response_model=OperationLogsPublic,
)
def read_operation_logs(
    session: SessionDep,
    pagination: PaginationParams = Depends(),
    order: OrderParams = Depends(),
    quick_search: str | None = Query(default=None, description="Quick search"),
    user_email: str | None = Query(
        default=None, description="Filter by user email snapshot"
    ),
    created_at_from: datetime | None = Query(
        default=None, description="Only logs created at or after this instant"
    ),
    created_at_to: datetime | None = Query(
        default=None, description="Only logs created at or before this instant"
    ),
) -> OperationLogsPublic:
    """
    Read operation logs.
    """
    check_order_params(OperationLog, order)
    start = _as_utc(created_at_from)
    end = _as_utc(created_at_to)
    if start is not None and end is not None and start > end:
        raise HTTPException(status_code=400, detail="Invalid time range")
    return crud.get_operation_logs(
        session=session,
        pagination=pagination,
        order_by=order.order_by or "created_at",
        order_direction=order.order_direction,
        quick_search=quick_search,
        user_email=user_email or None,
        created_at_from=start,
        created_at_to=end,
    )


@router.get(
    "/{id}",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_OPERATION_LOG_READ.value))
    ],
    response_model=OperationLogPublic,
)
def read_operation_log_by_id(id: uuid.UUID, session: SessionDep) -> OperationLogPublic:
    """
    Read a specific operation log by id.
    """
    operation_log = _get_or_404(session=session, id=id)
    return OperationLogPublic.model_validate(operation_log)


@router.delete(
    "/{id}",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_OPERATION_LOG_DELETE.value))
    ],
    response_model=Message,
)
def delete_operation_log(session: SessionDep, id: uuid.UUID) -> Message:
    """
    Delete a specific operation log.
    """
    operation_log = _get_or_404(session=session, id=id)
    crud.delete_operation_log(session=session, operation_log=operation_log)
    return Message(message="Operation log deleted successfully")
