import secrets
import warnings
from collections.abc import Sequence
from typing import Annotated, Any, Literal

from pydantic import (
    AnyUrl,
    BeforeValidator,
    PostgresDsn,
    computed_field,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Self


def parse_cors(v: Any) -> Sequence[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",")]
    elif isinstance(v, list | str):
        return v
    raise ValueError(v)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Use top level .env file (one level above ./backend/)
        env_file="../.env",
        env_ignore_empty=True,
        extra="ignore",
    )
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    # 60 minutes * 24 hours * 1 days = 1 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 1
    FRONTEND_HOST: str = "http://localhost:5173"
    ENVIRONMENT: Literal["local", "staging", "production"] = "local"

    BACKEND_CORS_ORIGINS: Annotated[
        Sequence[AnyUrl] | str, BeforeValidator(parse_cors)
    ] = []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def all_cors_origins(self) -> Sequence[str]:
        return [str(origin).rstrip("/") for origin in self.BACKEND_CORS_ORIGINS] + [
            self.FRONTEND_HOST
        ]

    PROJECT_NAME: str
    POSTGRES_SERVER: str
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> PostgresDsn:
        return PostgresDsn.build(
            scheme="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_SERVER,
            port=self.POSTGRES_PORT,
            path=self.POSTGRES_DB,
        )

    TEST_USER: str = "test"

    FIRST_SUPERUSER: str
    FIRST_SUPERUSER_PASSWORD: str

    OPEN_REGISTRATION: bool = False

    LOG_EXCLUDE_PATHS: Sequence[str] = [
        "/docs",
        f"{API_V1_STR}/openapi.json",
        f"{API_V1_STR}/utils/health-check/",
        f"{API_V1_STR}/menus/options",
        f"{API_V1_STR}/permissions/options",
    ]
    LOG_STATIC_PATHS: dict[str, str] = {
        f"{API_V1_STR}/login/access-token": "登录",
        f"{API_V1_STR}/login/test-token": "测试Token",
        f"{API_V1_STR}/operation-logs/submit": "query_params.menu_code",
        f"{API_V1_STR}/users/me": "个人信息",
        f"{API_V1_STR}/users/home": "首页",
        f"{API_V1_STR}/users/operation-logs": "个人操作日志",
        f"{API_V1_STR}/users/signup": "注册",
    }
    HOME_FEATURE_EXCLUDE_PATHS: Sequence[str] = [
        f"{API_V1_STR}/login/access-token",
        f"{API_V1_STR}/login/test-token",
        f"{API_V1_STR}/users/home",
        f"{API_V1_STR}/users/me",
        f"{API_V1_STR}/users/operation-logs",
    ]
    HOME_FEATURE_LIMIT: int = 5

    def _check_default_secret(self, var_name: str, value: str | None) -> None:
        if value == "changethis":
            message = (
                f'The value of {var_name} is "changethis", '
                "for security, please change it, at least for deployments."
            )
            if self.ENVIRONMENT == "local":
                warnings.warn(message, stacklevel=1)
            else:
                raise ValueError(message)

    @model_validator(mode="after")
    def _enforce_non_default_secrets(self) -> Self:
        self._check_default_secret("SECRET_KEY", self.SECRET_KEY)
        self._check_default_secret("POSTGRES_PASSWORD", self.POSTGRES_PASSWORD)
        self._check_default_secret(
            "FIRST_SUPERUSER_PASSWORD", self.FIRST_SUPERUSER_PASSWORD
        )

        return self


settings = Settings()  # type: ignore
