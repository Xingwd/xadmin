from sqlmodel import Session, select

from app.core.authorization import get_user_permissions
from app.core.permissions import SYSTEM_PERMISSION_CODES
from app.crud import permission as crud
from app.models.permission import Permission, PermissionOrigin
from tests.utils.role import create_role_with_codes
from tests.utils.user import create_random_user
from tests.utils.utils import random_lower_string


def test_sync_system_permissions_creates_catalog(db: Session) -> None:
    codes = {
        permission.code
        for permission in db.exec(
            select(Permission).where(Permission.origin == PermissionOrigin.system)
        ).all()
    }
    assert codes == set(SYSTEM_PERMISSION_CODES)


def test_sync_system_permissions_keeps_custom_metadata(db: Session) -> None:
    permission = crud.get_permission_by_code(session=db, code="system:user:read")
    assert permission is not None
    permission.title = "自定义标题"
    db.add(permission)
    db.commit()

    crud.sync_system_permissions(session=db)
    db.refresh(permission)
    assert permission.title == "自定义标题"


def test_create_update_delete_custom_permission(db: Session) -> None:
    code = f"ui:{random_lower_string()[:10]}:view"
    permission = crud.create_custom_permission(
        session=db, code=code, title="查看", description=None, menu_id=None
    )
    assert permission.origin == PermissionOrigin.custom
    assert permission.is_active is True

    updated = crud.update_permission_metadata(
        session=db,
        permission=permission,
        data={"title": "查看报表", "description": "desc"},
    )
    assert updated.title == "查看报表"

    # 未提供的字段保持原值
    patched = crud.update_permission_metadata(
        session=db, permission=updated, data={"description": "新描述"}
    )
    assert patched.title == "查看报表"
    assert patched.description == "新描述"

    crud.delete_custom_permission(session=db, permission=updated)
    assert crud.get_permission_by_code(session=db, code=code) is None


def test_inactive_permission_grants_nothing(db: Session) -> None:
    permission = crud.get_permission_by_code(session=db, code="system:role:read")
    assert permission is not None
    permission.is_active = False
    db.add(permission)
    db.commit()

    role = create_role_with_codes(db, [])  # 角色本身没有权限
    user = create_random_user(db)
    from app.crud import role as role_crud

    assert role.id is not None
    role_crud.set_user_roles(session=db, user=user, role_ids=[role.id])
    db.refresh(user)

    assert get_user_permissions(session=db, user=user) == []

    # 恢复，避免影响其他测试
    permission.is_active = True
    db.add(permission)
    db.commit()
