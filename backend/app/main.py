import json
import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.openapi.docs import (
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)
from fastapi.routing import APIRoute
from fastapi.utils import generate_unique_id
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import HTMLResponse

from app.api.main import api_router
from app.core.audit import get_audit_spec
from app.core.config import settings
from app.core.permissions import get_permission_spec
from app.crud import operation_log as operation_log_crud
from app.models.operation_log import OperationLogCreate

logger = logging.getLogger(__name__)


def custom_generate_unique_id(route: APIRoute) -> str:
    if route.include_in_schema:
        return f"{route.tags[0]}-{route.name}"
    return generate_unique_id(route)


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
    docs_url=None,
    redoc_url=None,
)

# Set all CORS enabled origins
if settings.all_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.all_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url=app.openapi_url or "/openapi.json",
        title=app.title + " - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css",
    )


@app.get(
    app.swagger_ui_oauth2_redirect_url or "/docs/oauth2-redirect",
    include_in_schema=False,
)
async def swagger_ui_redirect() -> HTMLResponse:
    return get_swagger_ui_oauth2_redirect_html()


@app.middleware("http")
async def save_operation_log(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    if request.method == "OPTIONS":
        return response

    # 路由级审计：权限路由由 PermissionSpec 推导，自助路由通过 @audit 显式声明，
    # 其余路由（健康检查、选项接口、404 等）默认不记录。
    route = request.scope.get("route")
    audit_spec = get_audit_spec(getattr(route, "endpoint", None))
    if audit_spec is not None and not audit_spec.enabled:
        return response

    permission_code = getattr(request.state, "permission_code", None)
    permission_spec = get_permission_spec(permission_code) if permission_code else None
    if audit_spec is None and permission_spec is None:
        return response

    title = (
        audit_spec.title if audit_spec is not None and audit_spec.title else None
    ) or (permission_spec.title if permission_spec is not None else None)
    menu_code = (
        audit_spec.menu_code
        if audit_spec is not None and audit_spec.menu_code
        else None
    ) or (permission_spec.menu_code if permission_spec is not None else None)

    user = getattr(request.state, "user", None)
    try:
        operation_log_crud.create_operation_log(
            OperationLogCreate(
                user_id=user.id if user else None,
                username=user.username if user else None,
                permission_code=permission_code,
                menu_code=menu_code,
                title=title,
                request_method=request.method,
                request_path=request.url.path,
                request_query_params=json.dumps(
                    dict(request.query_params), ensure_ascii=False
                ),
                response_status_code=response.status_code,
            )
        )
    except Exception:  # noqa: BLE001 - 审计写入失败不应影响业务响应
        logger.exception("Failed to write operation log")

    return response


app.include_router(api_router, prefix=settings.API_V1_STR)
