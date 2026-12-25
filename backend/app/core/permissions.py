from dataclasses import dataclass
from enum import StrEnum


class PermissionCode(StrEnum):
    """Stable permission codes enforced by the backend.

    The format is ``<domain>:<resource>:<action>``. A code never derives from an
    API path: renaming a route must not change the permission that protects it.
    """

    SYSTEM_MENU_READ = "system:menu:read"
    SYSTEM_MENU_CREATE = "system:menu:create"
    SYSTEM_MENU_UPDATE = "system:menu:update"
    SYSTEM_MENU_DELETE = "system:menu:delete"

    SYSTEM_PERMISSION_READ = "system:permission:read"
    SYSTEM_PERMISSION_CREATE = "system:permission:create"
    SYSTEM_PERMISSION_UPDATE = "system:permission:update"
    SYSTEM_PERMISSION_DELETE = "system:permission:delete"

    SYSTEM_ROLE_READ = "system:role:read"
    SYSTEM_ROLE_CREATE = "system:role:create"
    SYSTEM_ROLE_UPDATE = "system:role:update"
    SYSTEM_ROLE_DELETE = "system:role:delete"

    SYSTEM_USER_READ = "system:user:read"
    SYSTEM_USER_CREATE = "system:user:create"
    SYSTEM_USER_UPDATE = "system:user:update"
    SYSTEM_USER_DELETE = "system:user:delete"

    SYSTEM_OPERATION_LOG_READ = "system:operation-log:read"
    SYSTEM_OPERATION_LOG_DELETE = "system:operation-log:delete"


@dataclass(frozen=True)
class PermissionSpec:
    """Definition of a system permission.

    ``menu_code`` is only a display grouping hint used by the role assignment
    UI. It is not part of authorization.
    """

    code: PermissionCode
    title: str
    description: str
    menu_code: str | None = None


SYSTEM_PERMISSIONS: tuple[PermissionSpec, ...] = (
    PermissionSpec(
        PermissionCode.SYSTEM_MENU_READ,
        "查看菜单",
        "查看菜单树",
        menu_code="system.menus",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_MENU_CREATE,
        "新增菜单",
        "创建菜单",
        menu_code="system.menus",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_MENU_UPDATE,
        "编辑菜单",
        "修改菜单",
        menu_code="system.menus",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_MENU_DELETE,
        "删除菜单",
        "删除菜单",
        menu_code="system.menus",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_PERMISSION_READ,
        "查看权限",
        "查看权限目录",
        menu_code="system.permissions",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_PERMISSION_CREATE,
        "新增权限",
        "新增 UI-only 权限",
        menu_code="system.permissions",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_PERMISSION_UPDATE,
        "编辑权限",
        "修改 UI-only 权限",
        menu_code="system.permissions",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_PERMISSION_DELETE,
        "删除权限",
        "删除 UI-only 权限",
        menu_code="system.permissions",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_ROLE_READ,
        "查看角色",
        "查看角色及授权",
        menu_code="system.roles",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_ROLE_CREATE,
        "新增角色",
        "创建角色",
        menu_code="system.roles",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_ROLE_UPDATE,
        "编辑角色",
        "修改角色",
        menu_code="system.roles",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_ROLE_DELETE,
        "删除角色",
        "删除角色",
        menu_code="system.roles",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_USER_READ,
        "查看用户",
        "查看用户列表",
        menu_code="system.users",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_USER_CREATE,
        "新增用户",
        "创建用户",
        menu_code="system.users",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_USER_UPDATE,
        "编辑用户",
        "修改用户",
        menu_code="system.users",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_USER_DELETE,
        "删除用户",
        "删除用户",
        menu_code="system.users",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_OPERATION_LOG_READ,
        "查看操作日志",
        "查看操作日志",
        menu_code="system.operation-logs",
    ),
    PermissionSpec(
        PermissionCode.SYSTEM_OPERATION_LOG_DELETE,
        "删除操作日志",
        "删除操作日志",
        menu_code="system.operation-logs",
    ),
)

SYSTEM_PERMISSION_BY_CODE: dict[str, PermissionSpec] = {
    spec.code.value: spec for spec in SYSTEM_PERMISSIONS
}

SYSTEM_PERMISSION_CODES: frozenset[str] = frozenset(SYSTEM_PERMISSION_BY_CODE)


def get_permission_spec(code: str) -> PermissionSpec | None:
    return SYSTEM_PERMISSION_BY_CODE.get(code)
