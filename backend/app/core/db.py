from dataclasses import asdict, dataclass

from sqlmodel import Session, create_engine, delete, select

from app.core.config import settings
from app.core.permissions import PermissionCode
from app.models.link import RoleGrantLink, UserRoleLink
from app.models.menu import Menu, MenuItemType
from app.models.operation_log import OperationLog
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User, UserCreate

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)


@dataclass(frozen=True)
class MenuSeed:
    code: str
    title: str
    parent_code: str | None = None
    menu_item_type: MenuItemType | None = None
    path: str | None = None
    icon: str | None = None
    component: str | None = None
    url: str | None = None
    weight: int = 0
    cache: bool = False
    visibility_permission_code: PermissionCode | None = None
    remark: str | None = None


# 图标统一 lucide i-lucide-*，tab 菜单的逻辑组件名等于 code（见 #40）。
MENU_SEEDS: tuple[MenuSeed, ...] = (
    MenuSeed(
        code="home",
        title="主页",
        menu_item_type=MenuItemType.tab,
        path="home",
        icon="i-lucide-house",
        component="home",
        weight=999,
        cache=True,
        remark="主页banner文案",
    ),
    MenuSeed(
        code="routine",
        title="常规管理",
        path="routine",
        icon="i-lucide-settings",
        weight=2,
    ),
    MenuSeed(
        code="routine.user-info",
        title="个人信息",
        parent_code="routine",
        menu_item_type=MenuItemType.tab,
        path="routine/user-info",
        icon="i-lucide-user-round",
        component="routine.user-info",
        weight=1,
    ),
    MenuSeed(
        code="system",
        title="系统管理",
        path="system",
        icon="i-lucide-cog",
        weight=1,
    ),
    MenuSeed(
        code="system.menus",
        title="菜单管理",
        parent_code="system",
        menu_item_type=MenuItemType.tab,
        path="system/menus",
        icon="i-lucide-layout-grid",
        component="system.menus",
        weight=100,
        visibility_permission_code=PermissionCode.SYSTEM_MENU_READ,
    ),
    MenuSeed(
        code="system.permissions",
        title="权限管理",
        parent_code="system",
        menu_item_type=MenuItemType.tab,
        path="system/permissions",
        icon="i-lucide-lock",
        component="system.permissions",
        weight=99,
        visibility_permission_code=PermissionCode.SYSTEM_PERMISSION_READ,
    ),
    MenuSeed(
        code="system.roles",
        title="角色管理",
        parent_code="system",
        menu_item_type=MenuItemType.tab,
        path="system/roles",
        icon="i-lucide-users",
        component="system.roles",
        weight=98,
        visibility_permission_code=PermissionCode.SYSTEM_ROLE_READ,
    ),
    MenuSeed(
        code="system.users",
        title="用户管理",
        parent_code="system",
        menu_item_type=MenuItemType.tab,
        path="system/users",
        icon="i-lucide-user-cog",
        component="system.users",
        weight=97,
        visibility_permission_code=PermissionCode.SYSTEM_USER_READ,
    ),
    MenuSeed(
        code="system.operation-logs",
        title="操作日志",
        parent_code="system",
        menu_item_type=MenuItemType.tab,
        path="system/operation-logs",
        icon="i-lucide-scroll-text",
        component="system.operation-logs",
        weight=96,
        visibility_permission_code=PermissionCode.SYSTEM_OPERATION_LOG_READ,
    ),
)


def _seed_menus(*, session: Session) -> dict[str, Menu]:
    """Create missing seeded menus. Existing menus are left untouched."""
    existing = {menu.code: menu for menu in session.exec(select(Menu)).all()}
    created: dict[str, Menu] = {}

    for seed in MENU_SEEDS:
        if seed.code in existing:
            continue
        fields = asdict(seed)
        parent_code = fields.pop("parent_code")
        fields.pop("visibility_permission_code")
        parent = existing.get(parent_code) if parent_code else None
        menu = Menu.model_validate(
            {**fields, "parent_id": parent.id if parent else None}
        )
        session.add(menu)
        session.flush()
        existing[menu.code] = menu
        created[menu.code] = menu

    session.commit()
    return created


def _link_menu_visibility(*, session: Session, created_menus: dict[str, Menu]) -> None:
    if not created_menus:
        return
    permissions = {
        permission.code: permission
        for permission in session.exec(select(Permission)).all()
    }
    for seed in MENU_SEEDS:
        menu = created_menus.get(seed.code)
        if menu is None or seed.visibility_permission_code is None:
            continue
        permission = permissions.get(seed.visibility_permission_code.value)
        if permission is None:
            raise RuntimeError(
                "Seed references a missing permission: "
                f"{seed.visibility_permission_code.value}"
            )
        menu.visibility_permission_id = permission.id
        session.add(menu)
    session.commit()


def init_db(session: Session) -> None:
    """Create the bootstrap superuser and sync the seed data.

    This function is intentionally idempotent: it can run on every startup.
    Existing users, menus and permission display metadata are never overwritten,
    so edits made by an administrator survive restarts.
    """
    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        from app.crud.user import create_user

        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            is_superuser=True,
        )
        create_user(session=session, user_create=user_in)

    # 权限的 menu_id 分组引用菜单，因此先建菜单再同步权限目录
    created_menus = _seed_menus(session=session)

    from app.crud.permission import sync_system_permissions

    sync_system_permissions(session=session)
    _link_menu_visibility(session=session, created_menus=created_menus)


def clear_db(session: Session) -> None:
    """Delete all domain rows, in foreign-key-safe order."""
    session.exec(delete(RoleGrantLink))
    session.exec(delete(UserRoleLink))
    session.exec(delete(Menu))
    session.exec(delete(Permission))
    session.exec(delete(Role))
    session.exec(delete(User))
    session.exec(delete(OperationLog))
    session.commit()


def reset_db(session: Session) -> None:
    """Wipe the database and restore the seed baseline."""
    clear_db(session)
    init_db(session)
