from fastapi import APIRouter

from app.api.routes import (
    login,
    menus,
    operation_logs,
    permissions,
    private,
    roles,
    users,
    utils,
)
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router, tags=["login"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(
    permissions.router, prefix="/permissions", tags=["permissions"]
)
api_router.include_router(roles.router, prefix="/roles", tags=["roles"])
api_router.include_router(menus.router, prefix="/menus", tags=["menus"])
api_router.include_router(
    operation_logs.router, prefix="/operation-logs", tags=["operation-logs"]
)
api_router.include_router(utils.router, prefix="/utils", tags=["utils"])


if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
