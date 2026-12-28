import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Field, SQLModel

from app.api.common import check_order_field
from app.api.deps import SessionDep, require_permission
from app.core.permissions import PermissionCode
from app.crud import operation_log as crud
from app.models import Message, OperationLog, OperationLogPublic, OperationLogsPublic
from app.models.query import OrderDirection

router = APIRouter()


class OperationLogBatchDelete(SQLModel):
    ids: Sequence[uuid.UUID] = Field(default_factory=list)


@router.get(
    "/",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_OPERATION_LOG_READ.value))
    ],
    response_model=OperationLogsPublic,
)
def read_operation_logs(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    order_by: str | None = Query(None),
    order_direction: OrderDirection = Query(OrderDirection.desc),
    quick_search: str | None = Query(None, description="Quick search"),
    username: str | None = Query(None, description="Filter by username"),
    request_method: str | None = Query(None, description="Filter by request method"),
    response_status_code: int | None = Query(
        None, description="Filter by response status code"
    ),
    status_class: str | None = Query(
        None,
        pattern="^[1-5]xx$",
        description="Filter by status class, e.g. 2xx or 4xx",
    ),
) -> OperationLogsPublic:
    """Read operation logs with quick search, filters, sorting and pagination."""
    check_order_field(OperationLog, order_by)
    return crud.get_operation_logs(
        session=session,
        skip=skip,
        limit=limit,
        order_by=order_by or "created_at",
        order_direction=order_direction,
        quick_search=quick_search,
        username=username,
        request_method=request_method,
        response_status_code=response_status_code,
        status_class=status_class,
    )


@router.get(
    "/{id}",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_OPERATION_LOG_READ.value))
    ],
    response_model=OperationLogPublic,
)
def read_operation_log(session: SessionDep, id: uuid.UUID) -> OperationLogPublic:
    """Read a specific operation log with all fields."""
    operation_log = crud.get_operation_log_by_id(session=session, id=id)
    if operation_log is None:
        raise HTTPException(status_code=404, detail="Operation log not found")
    return OperationLogPublic.model_validate(operation_log)


@router.delete(
    "/{id}",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_OPERATION_LOG_DELETE.value))
    ],
    response_model=Message,
)
def delete_operation_log(session: SessionDep, id: uuid.UUID) -> Message:
    """Delete a specific operation log."""
    operation_log = crud.get_operation_log_by_id(session=session, id=id)
    if operation_log is None:
        raise HTTPException(status_code=404, detail="Operation log not found")
    crud.delete_operation_log(session=session, operation_log=operation_log)
    return Message(message="Operation log deleted successfully")


@router.post(
    "/batch-delete",
    dependencies=[
        Depends(require_permission(PermissionCode.SYSTEM_OPERATION_LOG_DELETE.value))
    ],
    response_model=Message,
)
def delete_operation_logs_batch(
    *, session: SessionDep, body: OperationLogBatchDelete
) -> Message:
    """Delete several operation logs in one request."""
    crud.delete_operation_logs(session=session, ids=body.ids)
    return Message(message="Operation logs deleted successfully")
