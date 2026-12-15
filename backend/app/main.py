import json
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.openapi.docs import (
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)
from fastapi.routing import APIRoute
from fastapi.utils import generate_unique_id
from sqlmodel import Session, select
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import HTMLResponse

from app.api.main import api_router
from app.core.config import settings
from app.core.db import engine
from app.core.permissions import get_permission_spec
from app.crud import operation_log as operation_log_crud
from app.models.menu import Menu
from app.models.operation_log import OperationLogCreate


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


def _get_menu_title(menu_code: str | None) -> str | None:
    if menu_code is None:
        return None
    with Session(engine) as session:
        menu = session.exec(select(Menu).where(Menu.code == menu_code)).first()
        return menu.title if menu is not None else None


@app.middleware("http")
async def save_operation_log(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)

    method, path = request.method, request.url.path
    if path not in settings.LOG_EXCLUDE_PATHS and method != "OPTIONS":
        # 获取用户信息
        user = getattr(request.state, "user", None)
        if user:
            user_id, username = user.id, user.username
        else:
            user_id, username = None, None

        permission_code = getattr(request.state, "permission_code", None)
        spec = get_permission_spec(permission_code) if permission_code else None
        menu_code = spec.menu_code if spec else None
        title = spec.title if spec else None

        static_title = settings.LOG_STATIC_PATHS.get(path)
        if static_title is not None:
            if static_title == "query_params.menu_code":
                menu_code = request.query_params.get("menu_code")
                title = _get_menu_title(menu_code)
            else:
                title = static_title

        operation_log_crud.create_operation_log(
            OperationLogCreate(
                user_id=user_id,
                username=username,
                permission_code=permission_code,
                menu_code=menu_code,
                title=title,
                request_method=method,
                request_path=path,
                request_query_params=json.dumps(
                    request.query_params._dict, ensure_ascii=False
                ),
                response_status_code=response.status_code,
            )
        )

    return response


app.include_router(api_router, prefix=settings.API_V1_STR)
