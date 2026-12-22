import uuid
from datetime import UTC, datetime
from typing import TypedDict

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models.operation_log import OperationLog
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import random_email, random_lower_string


class _LogsPage(TypedDict):
    data: list[dict[str, object]]
    count: int


def _create_log(
    db: Session,
    *,
    user_email: str,
    created_at: datetime,
    request_path: str = "/api/v1/example",
) -> OperationLog:
    log = OperationLog(
        user_email=user_email,
        title=random_lower_string(),
        request_method="POST",
        request_path=request_path,
        response_status_code=201,
        created_at=created_at,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def _read_logs(
    client: TestClient,
    headers: dict[str, str],
    **params: str | int | float | bool | None,
) -> _LogsPage:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        headers=headers,
        params=params,
    )
    assert r.status_code == 200
    body: _LogsPage = r.json()
    return body


def _all_logs(client: TestClient, headers: dict[str, str]) -> list[dict[str, object]]:
    body = _read_logs(
        client,
        headers,
        order_by="created_at",
        order_direction="desc",
        limit=1000,
    )
    return body["data"]


def _find_log(
    client: TestClient,
    headers: dict[str, str],
    *,
    method: str,
    path: str,
    status: int | None = None,
) -> dict[str, object] | None:
    for item in _all_logs(client, headers):
        if item["request_method"] != method:
            continue
        if item["request_path"] != path:
            continue
        if status is not None and item["response_status_code"] != status:
            continue
        return item
    return None


def test_write_operation_is_automatically_recorded(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    email = random_email()
    password = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/users/",
        headers=superuser_token_headers,
        json={"email": email, "password": password},
    )
    assert r.status_code == 201

    log = _find_log(
        client,
        superuser_token_headers,
        method="POST",
        path=f"{settings.API_V1_STR}/users/",
    )
    assert log is not None
    assert log["user_email"] == settings.FIRST_SUPERUSER
    assert log["request_method"] == "POST"
    assert log["request_path"] == f"{settings.API_V1_STR}/users/"
    assert log["response_status_code"] == 201
    assert log["permission_code"] == "system:user:create"
    assert log["menu_code"] == "system.users"
    assert log["title"] == "新增用户"
    assert log["created_at"]


def test_read_operation_is_not_recorded(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/", headers=superuser_token_headers)
    assert r.status_code == 200
    assert (
        client.post(
            f"{settings.API_V1_STR}/login/test-token", headers=superuser_token_headers
        ).status_code
        == 200
    )

    logs = _all_logs(client, superuser_token_headers)
    assert not any(
        log["request_path"] == f"{settings.API_V1_STR}/users/"
        and log["request_method"] == "GET"
        for log in logs
    )
    assert not any(
        log["request_path"] == f"{settings.API_V1_STR}/login/test-token" for log in logs
    )


def test_successful_login_is_recorded(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={
            "username": settings.FIRST_SUPERUSER,
            "password": settings.FIRST_SUPERUSER_PASSWORD,
        },
    )
    assert r.status_code == 200

    logs = _all_logs(client, superuser_token_headers)
    login_logs = [
        log
        for log in logs
        if log["request_path"] == f"{settings.API_V1_STR}/login/access-token"
    ]
    assert login_logs
    log = login_logs[0]
    assert log["user_email"] == settings.FIRST_SUPERUSER
    assert log["title"] == "登录"
    assert log["request_method"] == "POST"
    assert log["response_status_code"] == 200
    assert log["permission_code"] is None
    assert log["menu_code"] is None


def test_failed_login_is_not_recorded(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    email = random_email()
    r = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={"username": email, "password": random_lower_string()},
    )
    assert r.status_code == 400

    body = _read_logs(client, superuser_token_headers, quick_search=email, limit=100)
    assert body["data"] == []


def test_unauthenticated_write_is_not_recorded(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers={"Authorization": f"Bearer {random_lower_string()}"},
        json={"name": random_lower_string(), "code": random_lower_string()},
    )
    assert r.status_code == 401

    logs = _all_logs(client, superuser_token_headers)
    assert not any(
        log["request_path"] == f"{settings.API_V1_STR}/roles/"
        and log["response_status_code"] == 401
        for log in logs
    )


def test_operation_log_remains_readable_after_user_deleted(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    from app.crud import user as user_crud
    from app.models.user import User

    email = random_email()
    headers = authentication_token_from_email(
        client=client,
        email=email,
        permission_codes=["system:role:create"],
        db=db,
    )
    role_code = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=headers,
        json={"name": role_code, "code": role_code},
    )
    assert r.status_code == 201

    actor = user_crud.get_user_by_email(session=db, email=email)
    assert actor is not None
    actor_id = actor.id
    r = client.delete(
        f"{settings.API_V1_STR}/users/{actor_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    db.expire_all()
    assert db.get(User, actor_id) is None

    log = _find_log(
        client,
        superuser_token_headers,
        method="POST",
        path=f"{settings.API_V1_STR}/roles/",
    )
    assert log is not None
    assert log["user_email"] == email
    assert log["user_email"] == email
    assert log["user_id"] == str(actor_id)
    assert log["response_status_code"] == 201
    assert log["permission_code"] == "system:role:create"

    # 用户删除后，按邮箱筛选仍能读到其日志
    body = _read_logs(client, superuser_token_headers, user_email=email, limit=100)
    assert any(item["id"] == log["id"] for item in body["data"])


def test_failed_write_is_recorded_with_actor_and_status(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    email = random_email()
    headers = authentication_token_from_email(
        client=client,
        email=email,
        permission_codes=["system:user:delete"],
        db=db,
    )
    missing_id = uuid.uuid4()
    r = client.delete(
        f"{settings.API_V1_STR}/users/{missing_id}",
        headers=headers,
    )
    assert r.status_code == 404

    log = _find_log(
        client,
        superuser_token_headers,
        method="DELETE",
        path=f"{settings.API_V1_STR}/users/{missing_id}",
    )
    assert log is not None
    assert log["user_email"] == email
    assert log["permission_code"] == "system:user:delete"
    assert log["menu_code"] == "system.users"


def test_forbidden_write_is_recorded_without_wrong_attribution(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    email = random_email()
    headers = authentication_token_from_email(
        client=client,
        email=email,
        permission_codes=[],
        db=db,
    )
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=headers,
        json={"name": random_lower_string(), "code": random_lower_string()},
    )
    assert r.status_code == 403

    log = _find_log(
        client,
        superuser_token_headers,
        method="POST",
        path=f"{settings.API_V1_STR}/roles/",
        status=403,
    )
    assert log is not None
    assert log["user_email"] == email
    assert log["permission_code"] == "system:role:create"


def test_self_service_write_is_recorded_with_decorator_metadata(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    email = random_email()
    headers = authentication_token_from_email(client=client, email=email, db=db)
    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=headers,
        json={"full_name": "Audit Me"},
    )
    assert r.status_code == 200

    log = _find_log(
        client,
        superuser_token_headers,
        method="PATCH",
        path=f"{settings.API_V1_STR}/users/me",
    )
    assert log is not None
    assert log["user_email"] == email
    assert log["title"] == "修改个人信息"
    assert log["permission_code"] is None
    assert log["menu_code"] is None


def test_operation_log_keeps_email_snapshot_after_user_email_changes(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    old_email = random_email()
    new_email = random_email()
    headers = authentication_token_from_email(client=client, email=old_email, db=db)
    r = client.patch(
        f"{settings.API_V1_STR}/users/me",
        headers=headers,
        json={"email": new_email},
    )
    assert r.status_code == 200

    log = _find_log(
        client,
        superuser_token_headers,
        method="PATCH",
        path=f"{settings.API_V1_STR}/users/me",
    )
    assert log is not None
    assert log["user_email"] == old_email


def test_public_signup_is_not_attributed_to_a_user(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    email = random_email()
    r = client.post(
        f"{settings.API_V1_STR}/users/signup",
        json={"email": email, "password": random_lower_string()},
    )
    assert r.status_code == 403

    logs = _all_logs(client, superuser_token_headers)
    assert not any(
        log["request_path"] == f"{settings.API_V1_STR}/users/signup" for log in logs
    )


def test_read_operation_logs_requires_permission(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_read_operation_log_by_id_requires_permission(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/{uuid.uuid4()}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403


def test_delete_operation_log_requires_permission(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/{uuid.uuid4()}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403


def test_operation_log_crud_endpoints(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    from app.crud import operation_log as crud
    from app.models.operation_log import OperationLogCreate

    created = crud.create_operation_log(
        OperationLogCreate(
            user_email=random_email(),
            title=random_lower_string(),
            request_method="POST",
            request_path="/api/v1/example",
            response_status_code=201,
        )
    )

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/{created.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["id"] == str(created.id)

    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/{created.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["message"] == "Operation log deleted successfully"

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/{created.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Operation log not found"

    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404


def test_read_operation_logs_paginates_and_validates_order(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"limit": 1, "skip": 0, "order_by": "created_at"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"data", "count"}
    assert len(body["data"]) <= 1

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"order_by": random_lower_string()},
        headers=superuser_token_headers,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Invalid order field"


def test_filter_operation_logs_by_user_email(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    marker = random_lower_string()
    alice_email = f"alice_{marker}@example.com"
    bob_email = f"bob_{marker}@example.com"
    alice_log = _create_log(db, user_email=alice_email, created_at=datetime.now(UTC))
    _create_log(db, user_email=bob_email, created_at=datetime.now(UTC))

    body = _read_logs(client, superuser_token_headers, user_email=alice_email)
    assert body["count"] == 1
    assert [item["id"] for item in body["data"]] == [str(alice_log.id)]

    # 大小写不敏感、支持部分匹配
    body = _read_logs(client, superuser_token_headers, user_email=alice_email.upper())
    assert [item["id"] for item in body["data"]] == [str(alice_log.id)]
    body = _read_logs(client, superuser_token_headers, user_email=f"alice_{marker}")
    assert [item["id"] for item in body["data"]] == [str(alice_log.id)]

    # LIKE 通配符按字面处理，不会误匹配
    body = _read_logs(client, superuser_token_headers, user_email=f"alice%{marker}")
    assert body["count"] == 0


def test_filter_operation_logs_by_time_range(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    marker = random_lower_string()
    first = _create_log(
        db,
        user_email=f"first_{marker}@example.com",
        created_at=datetime(2020, 1, 1, 10, tzinfo=UTC),
    )
    second = _create_log(
        db,
        user_email=f"second_{marker}@example.com",
        created_at=datetime(2020, 1, 2, 10, tzinfo=UTC),
    )
    third = _create_log(
        db,
        user_email=f"third_{marker}@example.com",
        created_at=datetime(2020, 1, 3, 10, tzinfo=UTC),
    )

    body = _read_logs(
        client,
        superuser_token_headers,
        created_at_from="2020-01-02T00:00:00Z",
        created_at_to="2020-01-02T23:59:59Z",
    )
    assert body["count"] == 1
    assert [item["id"] for item in body["data"]] == [str(second.id)]

    # 边界包含
    body = _read_logs(
        client,
        superuser_token_headers,
        created_at_from="2020-01-02T10:00:00Z",
        created_at_to="2020-01-02T10:00:00Z",
    )
    assert [item["id"] for item in body["data"]] == [str(second.id)]

    # 不带时区的时间按 UTC 处理
    body = _read_logs(
        client,
        superuser_token_headers,
        created_at_from="2020-01-02T00:00:00",
        created_at_to="2020-01-02T23:59:59",
    )
    assert [item["id"] for item in body["data"]] == [str(second.id)]

    # 仅终点：第一、第二条
    body = _read_logs(
        client,
        superuser_token_headers,
        created_at_to="2020-01-02T23:59:59Z",
        order_by="created_at",
        order_direction="asc",
        limit=10,
    )
    assert {item["id"] for item in body["data"]} == {str(first.id), str(second.id)}

    # 仅起点：第二、第三条（按升序排在最前，避免受当前时间日志影响）
    body = _read_logs(
        client,
        superuser_token_headers,
        created_at_from="2020-01-02T00:00:00Z",
        order_by="created_at",
        order_direction="asc",
        limit=10,
    )
    ids = [item["id"] for item in body["data"]]
    assert str(first.id) not in ids
    assert str(second.id) in ids
    assert str(third.id) in ids


def test_filter_operation_logs_combines_filters_and_paginates(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    marker = random_lower_string()
    email = f"paged_{marker}@example.com"
    other_email = f"other_{marker}@example.com"
    created = [
        _create_log(
            db, user_email=email, created_at=datetime(2020, 2, day, 10, tzinfo=UTC)
        )
        for day in (1, 2, 3)
    ]
    _create_log(
        db, user_email=other_email, created_at=datetime(2020, 2, 2, 10, tzinfo=UTC)
    )

    params: dict[str, str | int | float | bool | None] = {
        "user_email": email,
        "created_at_from": "2020-02-01T00:00:00Z",
        "created_at_to": "2020-02-28T23:59:59Z",
        "order_by": "created_at",
        "order_direction": "desc",
        "limit": 2,
    }
    body = _read_logs(client, superuser_token_headers, skip=0, **params)
    assert body["count"] == 3
    assert [item["id"] for item in body["data"]] == [
        str(created[2].id),
        str(created[1].id),
    ]

    body = _read_logs(client, superuser_token_headers, skip=2, **params)
    assert body["count"] == 3
    assert [item["id"] for item in body["data"]] == [str(created[0].id)]


def test_read_operation_logs_rejects_inverted_time_range(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={
            "created_at_from": "2020-02-02T00:00:00Z",
            "created_at_to": "2020-02-01T00:00:00Z",
        },
        headers=superuser_token_headers,
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Invalid time range"


def test_read_operation_logs_rejects_malformed_time(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"created_at_from": "not-a-datetime"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 422


def test_quick_search_operation_logs_matches_title_and_code(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    marker = random_lower_string()
    email = f"quick_{marker}@example.com"
    log = _create_log(db, user_email=email, created_at=datetime.now(UTC))
    log.title = f"Unique Title {marker}"
    db.add(log)
    db.commit()

    body = _read_logs(client, superuser_token_headers, quick_search=marker)
    assert body["count"] == 1
    assert [item["id"] for item in body["data"]] == [str(log.id)]


def test_delete_own_account_logs_email_snapshot(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    email = random_email()
    headers = authentication_token_from_email(client=client, email=email, db=db)
    r = client.delete(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200

    log = _find_log(
        client,
        superuser_token_headers,
        method="DELETE",
        path=f"{settings.API_V1_STR}/users/me",
        status=200,
    )
    assert log is not None
    assert log["user_email"] == email
    assert log["title"] == "删除个人信息"


def test_unhandled_error_is_recorded_as_500(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.crud import role as role_crud
    from app.main import app

    def boom(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("boom")

    monkeypatch.setattr(role_crud, "create_role", boom)
    with TestClient(app, raise_server_exceptions=False) as failing_client:
        r = failing_client.post(
            f"{settings.API_V1_STR}/roles/",
            headers=superuser_token_headers,
            json={"name": random_lower_string(), "code": random_lower_string()},
        )
    assert r.status_code == 500

    log = _find_log(
        client,
        superuser_token_headers,
        method="POST",
        path=f"{settings.API_V1_STR}/roles/",
        status=500,
    )
    assert log is not None
    assert log["user_email"] == settings.FIRST_SUPERUSER
    assert log["permission_code"] == "system:role:create"


def test_open_signup_is_not_attributed_to_a_user(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    settings.OPEN_REGISTRATION = True
    try:
        email = random_email()
        r = client.post(
            f"{settings.API_V1_STR}/users/signup",
            json={"email": email, "password": random_lower_string()},
        )
        assert r.status_code == 201
    finally:
        settings.OPEN_REGISTRATION = False

    logs = _all_logs(client, superuser_token_headers)
    assert not any(
        log["request_path"] == f"{settings.API_V1_STR}/users/signup" for log in logs
    )
