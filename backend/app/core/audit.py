import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Request, Response
from sqlmodel import Session

from app.core.db import engine
from app.core.permissions import get_permission_spec
from app.crud import operation_log as operation_log_crud
from app.models import OperationLogCreate

logger = logging.getLogger(__name__)

AUDITED_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@dataclass(frozen=True)
class AuditSpec:
    """Metadata describing how a route is recorded in the operation log.

    Routes guarded by ``require_permission`` are audited automatically for
    write requests. Routes that only require authentication opt in with
    ``@audit(...)``. Routes without either are not audited.
    """

    title: str | None = None
    success_only: bool = False


def audit(
    title: str | None = None,
    *,
    success_only: bool = False,
) -> Callable[[Any], Any]:
    """Attach audit metadata to a route handler.

    Apply below the router decorator so the registered endpoint carries the
    metadata.
    """

    def decorator(func: Any) -> Any:
        func.__audit__ = AuditSpec(title=title, success_only=success_only)
        return func

    return decorator


def get_audit_spec(endpoint: Any) -> AuditSpec | None:
    return getattr(endpoint, "__audit__", None)


def _resolve_title_and_menu(
    *,
    audit_spec: AuditSpec | None,
    permission_code: str | None,
) -> tuple[str | None, str | None]:
    permission_spec = get_permission_spec(permission_code) if permission_code else None
    title = (audit_spec.title if audit_spec is not None else None) or (
        permission_spec.title if permission_spec is not None else None
    )
    menu_code = permission_spec.menu_code if permission_spec is not None else None
    return title, menu_code


def record_operation_log(request: Request, response: Response) -> None:
    """Persist an operation log for an audited write request, if applicable.

    Route-level auditing: permission-protected write requests are recorded
    automatically (including denied 4xx attempts); login success opts in via
    ``@audit(..., success_only=True)``. Reads and unannotated public routes are
    not recorded. Validation comes from the route metadata only; failures to
    write never affect the business response.
    """
    if request.method not in AUDITED_WRITE_METHODS:
        return

    route = request.scope.get("route")
    audit_spec = get_audit_spec(getattr(route, "endpoint", None))
    permission_code = getattr(request.state, "permission_code", None)
    if audit_spec is None and permission_code is None:
        return
    if (
        audit_spec is not None
        and audit_spec.success_only
        and response.status_code >= 400
    ):
        return

    title, menu_code = _resolve_title_and_menu(
        audit_spec=audit_spec, permission_code=permission_code
    )
    user = getattr(request.state, "user", None)
    query_params = dict(request.query_params)
    try:
        with Session(engine) as session:
            operation_log_crud.create_operation_log(
                session=session,
                operation_log_create=OperationLogCreate(
                    user_id=user.id if user else None,
                    username=user.username if user else None,
                    permission_code=permission_code,
                    menu_code=menu_code,
                    title=title,
                    request_method=request.method,
                    request_path=request.url.path,
                    request_query_params=(
                        json.dumps(query_params, ensure_ascii=False)
                        if query_params
                        else None
                    ),
                    response_status_code=response.status_code,
                ),
            )
    except Exception:  # noqa: BLE001 - 审计写入失败不应影响业务响应
        logger.exception("Failed to write operation log")
