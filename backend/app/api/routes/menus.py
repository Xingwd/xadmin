from collections.abc import Sequence

from fastapi import APIRouter, Depends

from app.api.deps import SessionDep, require_any_permission
from app.core.permissions import PermissionCode
from app.crud import menu as crud
from app.models.menu import MenuOption

router = APIRouter()


@router.get(
    "/options",
    dependencies=[
        Depends(
            require_any_permission(
                PermissionCode.SYSTEM_MENU_READ.value,
                PermissionCode.SYSTEM_MENU_CREATE.value,
                PermissionCode.SYSTEM_MENU_UPDATE.value,
                PermissionCode.SYSTEM_PERMISSION_READ.value,
                PermissionCode.SYSTEM_PERMISSION_CREATE.value,
                PermissionCode.SYSTEM_PERMISSION_UPDATE.value,
            )
        )
    ],
    response_model=Sequence[MenuOption],
)
def read_menu_options(session: SessionDep) -> Sequence[MenuOption]:
    """Read a flat menu list for selector controls."""
    return crud.get_menu_options(session=session)
