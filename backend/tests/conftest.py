from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlmodel import Session

from app.core.config import settings
from app.core.db import engine, init_db
from app.main import app
from app.models.link import RoleGrantLink, UserRoleLink
from app.models.menu import Menu
from app.models.operation_log import OperationLog
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User
from tests.utils.user import authentication_token_from_username
from tests.utils.utils import get_superuser_token_headers


@pytest.fixture(scope="session", autouse=True)
def db() -> Generator[Session, None, None]:
    with Session(engine) as session:
        init_db(session)
        yield session
        statement = delete(RoleGrantLink)
        session.execute(statement)
        statement = delete(UserRoleLink)
        session.execute(statement)
        statement = delete(Menu)
        session.execute(statement)
        statement = delete(Permission)
        session.execute(statement)
        statement = delete(Role)
        session.execute(statement)
        statement = delete(User)
        session.execute(statement)
        statement = delete(OperationLog)
        session.execute(statement)
        session.commit()
        # 恢复开发库的种子数据，避免本地跑完 pytest 后无法登录或影响后续 e2e
        init_db(session)


@pytest.fixture(scope="module")
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def superuser_token_headers(client: TestClient) -> dict[str, str]:
    return get_superuser_token_headers(client)


@pytest.fixture(scope="module")
def normal_user_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_username(
        client=client, username=settings.TEST_USER, db=db
    )
