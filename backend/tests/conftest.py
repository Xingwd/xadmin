from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from app.core.config import settings
from app.core.db import engine, init_db
from app.main import app
from app.models.link import RoleGrantLink, UserRoleLink
from app.models.menu import Menu
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import get_superuser_token_headers


@pytest.fixture(scope="session", autouse=True)
def db() -> Generator[Session]:
    with Session(engine) as session:
        init_db(session)
        yield session
        session.execute(delete(RoleGrantLink))
        session.execute(delete(UserRoleLink))
        session.execute(delete(Menu))
        session.execute(delete(Permission))
        session.execute(delete(Role))
        session.execute(delete(User))
        session.commit()
        # 恢复种子数据，避免本地跑完测试后无法登录或影响后续 e2e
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
    return authentication_token_from_email(
        client=client, email=settings.EMAIL_TEST_USER, db=db
    )
