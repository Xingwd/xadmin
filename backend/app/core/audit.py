from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AuditSpec:
    """Metadata describing how a route is recorded in the operation log.

    Routes guarded by ``require_permission`` are audited automatically using
    their ``PermissionSpec``. Routes that only require authentication must opt
    in with ``@audit(...)``. Routes without either are not audited.
    """

    title: str | None = None
    menu_code: str | None = None
    enabled: bool = True


def audit(
    title: str | None = None,
    *,
    menu_code: str | None = None,
    enabled: bool = True,
) -> Callable[[Any], Any]:
    """Attach audit metadata to a route handler.

    Apply below the router decorator so the registered endpoint carries the
    metadata::

        @router.get("/me")
        @audit("查看个人信息")
        def read_user_me(...): ...
    """

    def decorator(func: Any) -> Any:
        func.__audit__ = AuditSpec(title=title, menu_code=menu_code, enabled=enabled)
        return func

    return decorator


def get_audit_spec(endpoint: Any) -> AuditSpec | None:
    return getattr(endpoint, "__audit__", None)
