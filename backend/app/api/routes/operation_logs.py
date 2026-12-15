import json
import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.common import check_order_params
from app.api.deps import (
    CurrentUser,
    SessionDep,
    build_common_search_params,
    require_permission,
)
from app.core.permissions import PermissionCode
from app.crud import menu as menu_crud
from app.crud import operation_log as crud
from app.models import Message
from app.models.menu import UserMenuTreePublic
from app.models.operation_log import (
    OperationLog,
    OperationLogCreate,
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


def _collect_menu_codes(menus: Sequence[UserMenuTreePublic]) -> set[str]:
    codes: set[str] = set()
    for menu in menus:
        codes.add(menu.code)
        codes.update(_collect_menu_codes(menu.children or []))
    return codes


@router.post("/submit")
def submit_operation_log(
    *,
    menu_code: str,
    session: SessionDep,
    current_user: CurrentUser,
    request: Request,
) -> Message:
    """
    Record that the current user opened a menu (used by iframe/link menus).

    This endpoint writes its own audit record; the generic middleware does not
    log it because it has no permission dependency or @audit annotation.
    """
    menu = menu_crud.get_menu_by_code(session=session, code=menu_code)
    if menu is None or not menu.status:
        raise HTTPException(status_code=404, detail="Menu not found")
    visible_codes = _collect_menu_codes(
        menu_crud.get_user_menus(session=session, user=current_user)
    )
    if menu_code not in visible_codes:
        raise HTTPException(status_code=403, detail="Not enough permissions")

    crud.create_operation_log(
        OperationLogCreate(
            user_id=current_user.id,
            username=current_user.username,
            menu_code=menu.code,
            title=menu.title,
            request_method=request.method,
            request_path=request.url.path,
            request_query_params=json.dumps(
                {"menu_code": menu_code}, ensure_ascii=False
            ),
            response_status_code=200,
        )
    )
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
