import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.common import check_order_params
from app.api.deps import (
    CurrentUser,
    SessionDep,
    build_common_search_params,
    require_permission,
)
from app.core.permissions import PermissionCode
from app.crud import operation_log as crud
from app.models import Message
from app.models.operation_log import (
    OperationLog,
    OperationLogPublic,
    OperationLogsPublic,
)
from app.models.query import CommonSearchParam, OrderParams, PaginationParams

router = APIRouter()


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
    quick_search: str = Query(None, description="Quick search"),
    common_search: Sequence[CommonSearchParam] = Depends(build_common_search_params),
) -> OperationLogsPublic:
    """
    Read operation logs
    """
    check_order_params(OperationLog, order)

    return crud.get_operation_logs(
        session=session,
        pagination=pagination,
        order_by=order.order_by or "created_at",
        order_direction=order.order_direction,
        quick_search=quick_search,
        common_search=common_search,
    )


@router.get("/submit")
async def submit_operation_log(menu_code: str, _current_user: CurrentUser) -> Message:
    """
    Proactively submit an operation log. Authentication only.

    The middleware records the request; this endpoint exists so iframe/link
    menus can be counted as used features.
    """
    return Message(message=f"Operation log for {menu_code} generated successfully")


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
    operation_log = session.get(OperationLog, id)
    if not operation_log:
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
    """
    Delete a specific operation log.
    """
    operation_log = session.get(OperationLog, id)
    if not operation_log:
        raise HTTPException(status_code=404, detail="Operation log not found")
    crud.delete_operation_log(session=session, operation_log=operation_log)
    return Message(message="Operation log deleted successfully")
