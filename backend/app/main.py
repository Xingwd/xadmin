from collections.abc import Awaitable, Callable
from pathlib import Path

import sentry_sdk
from fastapi import FastAPI, Request, Response
from fastapi.routing import APIRoute
from fastapi.utils import generate_unique_id
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

from app.api.main import api_router
from app.core.audit import save_operation_log
from app.core.config import settings

FRONTEND_DIR = Path(__file__).parent / "frontend"


def custom_generate_unique_id(route: APIRoute) -> str:
    if route.include_in_schema:
        return f"{route.tags[0]}-{route.name}"
    return generate_unique_id(route)


if settings.SENTRY_DSN and settings.FASTAPI_ENV != "development":
    sentry_sdk.init(dsn=str(settings.SENTRY_DSN), enable_tracing=True)

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_HOST],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def save_operation_log_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        response = await call_next(request)
    except Exception:
        # 审计写入是同步 DB 操作，放到线程池，避免阻塞事件循环
        await run_in_threadpool(save_operation_log, request, 500)
        raise
    await run_in_threadpool(save_operation_log, request, response.status_code)
    return response


app.include_router(api_router, prefix=settings.API_V1_STR)
# Nuxt 静态产物自带 404.html；auto 回退会让深链返回 404 状态码，固定用 index.html 回退。
# FastAPI 的 check_dir="auto" 只看 os.environ["FASTAPI_ENV"]，读不到 .env 里的值；
# 这里按 settings 判定，让全新 worktree 里直接跑 pytest 时无需先构建前端产物。
app.frontend(
    "/",
    directory=FRONTEND_DIR,
    fallback="index.html",
    check_dir=settings.FASTAPI_ENV != "development",
)
