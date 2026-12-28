from dataclasses import dataclass

from sqlmodel import Session, create_engine, select

from app.core.config import settings
from app.models import (
    Menu,
    MenuItemType,
    Permission,
    User,
    UserCreate,
)

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)


@dataclass(frozen=True)
class MenuSeed:
    code: str
    title: str
    parent: str | None = None
    menu_item_type: MenuItemType | None = None
    path: str | None = None
    icon: str | None = None
    component: str | None = None
    url: str | None = None
    weight: int = 0
    cache: bool = False
    visibility_permission: str | None = None
    remark: str | None = None


MENU_SEEDS: tuple[MenuSeed, ...] = (
    MenuSeed(
        code="dashboard",
        title="仪表盘",
        menu_item_type=MenuItemType.tab,
        path="/",
        icon="i-lucide-house",
        component="dashboard",
        weight=999,
        cache=True,
    ),
    MenuSeed(
        code="items",
        title="条目",
        menu_item_type=MenuItemType.tab,
        path="items",
        icon="i-lucide-briefcase",
        component="items",
        weight=998,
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
        title="个人中心",
        parent="routine",
        menu_item_type=MenuItemType.tab,
        path="routine/user-info",
        icon="i-lucide-user",
        component="routine.user-info",
        weight=10,
    ),
    MenuSeed(
        code="routine.config",
        title="系统配置",
        parent="routine",
        menu_item_type=MenuItemType.tab,
        path="routine/config",
        icon="i-lucide-sliders-horizontal",
        component="routine.config",
        weight=9,
    ),
    MenuSeed(
        code="routine.attachments",
        title="附件管理",
        parent="routine",
        menu_item_type=MenuItemType.tab,
        path="routine/attachments",
        icon="i-lucide-paperclip",
        component="routine.attachments",
        weight=8,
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
        parent="system",
        menu_item_type=MenuItemType.tab,
        path="system/menus",
        icon="i-lucide-list-tree",
        component="system.menus",
        weight=100,
        visibility_permission="system:menu:read",
    ),
    MenuSeed(
        code="system.permissions",
        title="权限管理",
        parent="system",
        menu_item_type=MenuItemType.tab,
        path="system/permissions",
        icon="i-lucide-lock",
        component="system.permissions",
        weight=99,
        visibility_permission="system:permission:read",
    ),
    MenuSeed(
        code="system.roles",
        title="角色管理",
        parent="system",
        menu_item_type=MenuItemType.tab,
        path="system/roles",
        icon="i-lucide-shield",
        component="system.roles",
        weight=98,
        visibility_permission="system:role:read",
    ),
    MenuSeed(
        code="system.users",
        title="用户管理",
        parent="system",
        menu_item_type=MenuItemType.tab,
        path="system/users",
        icon="i-lucide-users",
        component="system.users",
        weight=97,
        visibility_permission="system:user:read",
    ),
    MenuSeed(
        code="system.operation-logs",
        title="操作日志",
        parent="system",
        menu_item_type=MenuItemType.tab,
        path="system/operation-logs",
        icon="i-lucide-scroll-text",
        component="system.operation-logs",
        weight=96,
        visibility_permission="system:operation-log:read",
    ),
)


def init_db(session: Session) -> None:
    """Create the bootstrap superuser, menus, and system permission catalog.

    This function is intentionally idempotent: it can run on every startup.
    It never overwrites menus an administrator has created or edited.
    """
    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        # 延迟导入避免循环依赖
        from app.crud.user import default_username

        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            username=default_username(str(settings.FIRST_SUPERUSER)),
            password=settings.FIRST_SUPERUSER_PASSWORD,
            is_superuser=True,
        )
        # app.crud.user 依赖于 app.core.db，延迟导入避免循环
        from app.crud import user as crud_user

        crud_user.create_user(session=session, user_create=user_in)

    created_menus = seed_menus(session=session)
    _sync_permissions(session=session)
    _link_menu_visibility(session=session, created_menus=created_menus)


def seed_menus(session: Session) -> dict[str, Menu]:
    """Create missing seeded menus. Existing menus are left untouched."""
    existing = {menu.code: menu for menu in session.exec(select(Menu)).all()}
    created: dict[str, Menu] = {}

    for seed in MENU_SEEDS:
        if seed.code in existing:
            continue
        parent = existing.get(seed.parent) if seed.parent else None
        menu = Menu.model_validate(
            {
                "code": seed.code,
                "title": seed.title,
                "parent_id": parent.id if parent else None,
                "menu_item_type": seed.menu_item_type,
                "path": seed.path,
                "icon": seed.icon,
                "component": seed.component,
                "url": seed.url,
                "weight": seed.weight,
                "cache": seed.cache,
                "remark": seed.remark,
            }
        )
        session.add(menu)
        session.flush()
        existing[menu.code] = menu
        created[menu.code] = menu

    session.commit()
    return created


def _sync_permissions(session: Session) -> None:
    # app.crud.permission 依赖于 app.core.db，延迟导入避免循环
    from app.crud import permission as crud_permission

    crud_permission.sync_system_permissions(session=session)


def _link_menu_visibility(*, session: Session, created_menus: dict[str, Menu]) -> None:
    if not created_menus:
        return
    permissions = {
        permission.code: permission
        for permission in session.exec(select(Permission)).all()
    }
    for seed in MENU_SEEDS:
        menu = created_menus.get(seed.code)
        if menu is None or seed.visibility_permission is None:
            continue
        permission = permissions.get(seed.visibility_permission)
        if permission is None:
            continue
        menu.visibility_permission_id = permission.id
        session.add(menu)
    session.commit()
