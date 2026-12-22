import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import Request

from app.core.permissions import get_permission_spec
from app.crud import operation_log as operation_log_crud
from app.models.operation_log import OperationLogCreate

logger = logging.getLogger(__name__)

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@dataclass(frozen=True)
class AuditSpec:
    """Metadata describing how a route is recorded in the operation log.

    Every authenticated write request (POST / PUT / PATCH / DELETE) is audited
    automatically by the middleware. Routes guarded by ``require_permission``
    derive their title and menu from the matching ``PermissionSpec``;
    authenticated-only write routes can supply display metadata with
    ``@audit(...)``. Protocol-level POST routes that are semantically read-only
    opt out with ``@audit(enabled=False)``.
    """

    title: str | None = None
    enabled: bool = True


@dataclass(frozen=True)
class AuditActor:
    """Immutable snapshot of the authenticated caller taken at auth time.

    Captured before the handler runs so a route that changes or deletes the
    caller's own account still logs the identity that authenticated the
    request.
    """

    id: UUID
    email: str


def set_audit_actor(request: Request, *, id: UUID, email: str) -> None:
    request.state.audit_actor = AuditActor(id=id, email=email)


def get_audit_actor(request: Request) -> AuditActor | None:
    actor: AuditActor | None = getattr(request.state, "audit_actor", None)
    return actor


def set_audit_permission_code(request: Request, code: str) -> None:
    request.state.audit_permission_code = code


def get_audit_permission_code(request: Request) -> str | None:
    code: str | None = getattr(request.state, "audit_permission_code", None)
    return code


def audit(
    title: str | None = None,
    *,
    enabled: bool = True,
) -> Callable[[Any], Any]:
    """Attach audit metadata to a route handler.

    Apply below the router decorator so the registered endpoint carries the
    metadata::

        @router.patch("/me")
        @audit("修改个人信息")
        def update_user_me(...): ...
    """

    def decorator(func: Any) -> Any:
        func.__audit__ = AuditSpec(title=title, enabled=enabled)
        return func

    return decorator


def get_audit_spec(endpoint: Any) -> AuditSpec | None:
    return getattr(endpoint, "__audit__", None)


def save_operation_log(request: Request, status_code: int) -> None:
    """Record an authenticated write request, if the route is auditable.

    Reads, unauthenticated requests (no actor snapshot) and routes opted out
    with ``@audit(enabled=False)`` produce no log. Audit failures never affect
    the business response.
    """
    if request.method not in WRITE_METHODS:
        return
    actor = get_audit_actor(request)
    if actor is None:
        return

    route = request.scope.get("route")
    audit_spec = get_audit_spec(getattr(route, "endpoint", None))
    if audit_spec is not None and not audit_spec.enabled:
        return

    permission_code = get_audit_permission_code(request)
    permission_spec = get_permission_spec(permission_code) if permission_code else None

    def pick(spec_value: str | None, permission_value: str | None) -> str | None:
        return spec_value or permission_value

    title = pick(
        audit_spec.title if audit_spec is not None else None,
        permission_spec.title if permission_spec is not None else None,
    )
    menu_code = permission_spec.menu_code if permission_spec is not None else None

    try:
        operation_log_crud.create_operation_log(
            OperationLogCreate(
                user_id=actor.id,
                user_email=actor.email,
                permission_code=permission_code,
                menu_code=menu_code,
                title=title,
                request_method=request.method,
                request_path=request.url.path,
                request_query_params=json.dumps(
                    dict(request.query_params), ensure_ascii=False
                ),
                response_status_code=status_code,
            )
        )
    except Exception:  # noqa: BLE001 - 审计写入失败不应影响业务响应
        logger.exception("Failed to write operation log")
