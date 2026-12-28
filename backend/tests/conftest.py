import os
from collections.abc import Generator

# FastAPI's app.frontend() checks the process environment (not settings) for the
# frontend build directory unless FASTAPI_ENV=development; tests run without a build.
os.environ.setdefault("FASTAPI_ENV", "development")

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from app.core.config import settings
from app.core.db import engine, init_db
from app.main import app
from app.models import (
    Item,
    Menu,
    OperationLog,
    Permission,
    Role,
    RoleGrantLink,
    User,
    UserRoleLink,
)
from tests.utils.user import authentication_token_from_username
from tests.utils.utils import get_superuser_token_headers


@pytest.fixture(scope="session", autouse=True)
def db() -> Generator[Session]:
    with Session(engine) as session:
        init_db(session)
        yield session
        for model in (
            RoleGrantLink,
            UserRoleLink,
            Item,
            Menu,
            Permission,
            Role,
            User,
            OperationLog,
        ):
            session.execute(delete(model))
        session.commit()
        init_db(session)


@pytest.fixture(scope="module")
def client() -> Generator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def superuser_token_headers(client: TestClient) -> dict[str, str]:
    return get_superuser_token_headers(client)


@pytest.fixture(scope="module")
def normal_user_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_username(
        client=client, username=settings.EMAIL_TEST_USER, db=db
    )
