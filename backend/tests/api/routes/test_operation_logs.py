import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.crud import operation_log as operation_log_crud
from app.models import OperationLog, OperationLogCreate, User
from tests.utils.user import (
    authentication_token_from_username,
    create_random_user,
    user_authentication_headers,
)
from tests.utils.utils import random_lower_string


def _logs_by_username(db: Session, username: str) -> list[OperationLog]:
    db.expire_all()
    return list(
        db.exec(
            select(OperationLog)
            .where(OperationLog.username == username)
            .order_by(OperationLog.created_at.desc())
        ).all()
    )


def _superuser(db: Session) -> User:
    user = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    return user


def test_login_success_is_audited(client: TestClient, db: Session) -> None:
    password = random_lower_string()
    user = create_random_user(db, password=password)

    user_authentication_headers(
        client=client, username=user.username, password=password
    )

    logs = _logs_by_username(db, user.username)
    assert len(logs) == 1
    log = logs[0]
    assert log.user_id == user.id
    assert log.title == "登录"
    assert log.request_method == "POST"
    assert log.request_path == f"{settings.API_V1_STR}/login/access-token"
    assert log.response_status_code == 200
    assert log.permission_code is None
    assert log.menu_code is None
    assert log.request_query_params is None
    assert log.created_at is not None


def test_failed_login_is_not_audited(client: TestClient, db: Session) -> None:
    username = f"missing_{random_lower_string()[:12]}@example.com"
    r = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={"username": username, "password": random_lower_string()},
    )
    assert r.status_code == 400
    assert _logs_by_username(db, username) == []


def test_protected_write_is_audited(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=superuser_token_headers,
        json={
            "name": f"审计角色{random_lower_string()[:8]}",
            "code": random_lower_string(),
        },
    )
    assert r.status_code == 201

    superuser = _superuser(db)
    db.expire_all()
    log = db.exec(
        select(OperationLog)
        .where(
            OperationLog.request_method == "POST",
            OperationLog.request_path == f"{settings.API_V1_STR}/roles/",
            OperationLog.permission_code == "system:role:create",
            OperationLog.user_id == superuser.id,
        )
        .order_by(OperationLog.created_at.desc())
    ).first()
    assert log is not None
    assert log.username == superuser.username
    assert log.title == "新增角色"
    assert log.menu_code == "system.roles"
    assert log.response_status_code == 201
    assert log.request_query_params is None


def test_protected_write_query_params_are_audited(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        params={"note": "audit-me"},
        headers=superuser_token_headers,
        json={
            "name": f"参数角色{random_lower_string()[:8]}",
            "code": random_lower_string(),
        },
    )
    assert r.status_code == 201

    db.expire_all()
    log = db.exec(
        select(OperationLog)
        .where(
            OperationLog.request_path == f"{settings.API_V1_STR}/roles/",
            OperationLog.request_query_params == '{"note": "audit-me"}',
        )
        .order_by(OperationLog.created_at.desc())
    ).first()
    assert log is not None
    assert log.request_method == "POST"


def test_read_requests_are_not_audited(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    before = len(db.exec(select(OperationLog)).all())
    r = client.get(f"{settings.API_V1_STR}/roles/", headers=superuser_token_headers)
    assert r.status_code == 200
    db.expire_all()
    after = len(db.exec(select(OperationLog)).all())
    assert after == before


def test_denied_protected_write_is_audited(client: TestClient, db: Session) -> None:
    username = random_lower_string()[:20]
    headers = authentication_token_from_username(
        client=client, username=username, db=db
    )
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=headers,
        json={"name": "拒绝角色", "code": random_lower_string()},
    )
    assert r.status_code == 403

    db.expire_all()
    log = db.exec(
        select(OperationLog).where(
            OperationLog.username == username,
            OperationLog.request_path == f"{settings.API_V1_STR}/roles/",
        )
    ).first()
    assert log is not None
    assert log.permission_code == "system:role:create"
    assert log.title == "新增角色"
    assert log.menu_code == "system.roles"
    assert log.response_status_code == 403


def _seed_log(
    db: Session,
    *,
    username: str,
    title: str,
    request_method: str = "POST",
    request_path: str = "/api/v1/roles/",
    response_status_code: int = 200,
    menu_code: str | None = "system.roles",
    permission_code: str | None = "system:role:create",
    user_id: uuid.UUID | None = None,
) -> OperationLog:
    return operation_log_crud.create_operation_log(
        session=db,
        operation_log_create=OperationLogCreate(
            user_id=user_id,
            username=username,
            title=title,
            request_method=request_method,
            request_path=request_path,
            request_query_params='{"page": 1}',
            response_status_code=response_status_code,
            menu_code=menu_code,
            permission_code=permission_code,
        ),
    )


def test_read_operation_logs_returns_data_and_count(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    marker = f"日志分页{random_lower_string()[:10]}"
    _seed_log(db, username=f"user_{marker}", title=f"{marker}-a")
    _seed_log(db, username=f"user_{marker}", title=f"{marker}-b")
    _seed_log(db, username=f"user_{marker}", title=f"{marker}-c")

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"quick_search": marker, "skip": 1, "limit": 2},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 3
    assert len(body["data"]) == 2


def test_read_operation_logs_supports_filters_and_sorting(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    marker = f"筛选{random_lower_string()[:10]}"
    _seed_log(
        db,
        username=f"alice_{marker}",
        title=f"{marker}-post",
        request_method="POST",
        response_status_code=201,
    )
    _seed_log(
        db,
        username=f"bob_{marker}",
        title=f"{marker}-delete",
        request_method="DELETE",
        response_status_code=403,
    )

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"quick_search": marker, "request_method": "DELETE"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data) == 1
    assert data[0]["request_method"] == "DELETE"
    assert data[0]["response_status_code"] == 403

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"quick_search": marker, "username": f"alice_{marker}"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert [item["title"] for item in r.json()["data"]] == [f"{marker}-post"]

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"quick_search": marker, "response_status_code": 403},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert [item["title"] for item in r.json()["data"]] == [f"{marker}-delete"]

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={
            "quick_search": marker,
            "order_by": "title",
            "order_direction": "asc",
        },
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert [item["title"] for item in r.json()["data"]] == [
        f"{marker}-delete",
        f"{marker}-post",
    ]


def test_read_operation_logs_filters_by_status_class(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    marker = f"状态档位{random_lower_string()[:10]}"
    _seed_log(
        db, username=f"u_{marker}", title=f"{marker}-ok", response_status_code=201
    )
    _seed_log(
        db, username=f"u_{marker}", title=f"{marker}-denied", response_status_code=403
    )
    _seed_log(
        db, username=f"u_{marker}", title=f"{marker}-boom", response_status_code=500
    )

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"quick_search": marker, "status_class": "4xx"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert [item["title"] for item in r.json()["data"]] == [f"{marker}-denied"]

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"quick_search": marker, "status_class": "2xx"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert [item["title"] for item in r.json()["data"]] == [f"{marker}-ok"]


def test_read_operation_logs_rejects_invalid_status_class(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"status_class": "2"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 422


def test_read_operation_logs_invalid_order_field(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"order_by": "not_a_column"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 400


def test_read_operation_log_detail_contains_full_fields(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    marker = f"详情{random_lower_string()[:10]}"
    log = _seed_log(db, username=f"user_{marker}", title=f"{marker}-detail")

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/{log.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    detail = r.json()
    assert detail["id"] == str(log.id)
    assert detail["username"] == f"user_{marker}"
    assert detail["title"] == f"{marker}-detail"
    assert detail["request_method"] == "POST"
    assert detail["request_path"] == "/api/v1/roles/"
    assert detail["request_query_params"] == '{"page": 1}'
    assert detail["response_status_code"] == 200
    assert detail["permission_code"] == "system:role:create"
    assert detail["menu_code"] == "system.roles"
    assert detail["created_at"] is not None


def test_read_operation_log_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/00000000-0000-0000-0000-000000000000",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404


def test_delete_operation_log(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    log = _seed_log(db, username="del", title="待删除日志")
    log_id = log.id
    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/{log_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    db.expire_all()
    assert db.get(OperationLog, log_id) is None


def test_delete_operation_log_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/00000000-0000-0000-0000-000000000000",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404


def test_batch_delete_operation_logs(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    keep = _seed_log(db, username="batch-keep", title="保留日志")
    first = _seed_log(db, username="batch", title="批量一")
    second = _seed_log(db, username="batch", title="批量二")
    keep_id, first_id, second_id = keep.id, first.id, second.id

    r = client.post(
        f"{settings.API_V1_STR}/operation-logs/batch-delete",
        headers=superuser_token_headers,
        json={"ids": [str(first_id), str(second_id)]},
    )
    assert r.status_code == 200
    db.expire_all()
    assert db.get(OperationLog, first_id) is None
    assert db.get(OperationLog, second_id) is None
    assert db.get(OperationLog, keep_id) is not None


def test_operation_log_routes_require_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    log = _seed_log(db, username="perm", title="权限日志")
    log_id = log.id
    headers = normal_user_token_headers
    assert (
        client.get(
            f"{settings.API_V1_STR}/operation-logs/", headers=headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"{settings.API_V1_STR}/operation-logs/{log_id}", headers=headers
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"{settings.API_V1_STR}/operation-logs/{log_id}", headers=headers
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{settings.API_V1_STR}/operation-logs/batch-delete",
            headers=headers,
            json={"ids": [str(log_id)]},
        ).status_code
        == 403
    )


def test_operation_log_manager_needs_matching_permissions(
    client: TestClient, db: Session
) -> None:
    log = _seed_log(db, username="reader", title="只读管理")
    log_id = log.id
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=["system:operation-log:read"],
        db=db,
    )
    assert (
        client.get(
            f"{settings.API_V1_STR}/operation-logs/", headers=headers
        ).status_code
        == 200
    )
    assert (
        client.delete(
            f"{settings.API_V1_STR}/operation-logs/{log_id}", headers=headers
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{settings.API_V1_STR}/operation-logs/batch-delete",
            headers=headers,
            json={"ids": [str(log_id)]},
        ).status_code
        == 403
    )
    db.expire_all()
    assert db.get(OperationLog, log_id) is not None


def test_read_my_operation_logs_returns_only_own_records(
    client: TestClient, db: Session
) -> None:
    owner_name = random_lower_string()[:20]
    other_name = random_lower_string()[:20]
    owner_headers = authentication_token_from_username(
        client=client, username=owner_name, db=db
    )
    authentication_token_from_username(client=client, username=other_name, db=db)

    owner = db.exec(select(User).where(User.username == owner_name)).one()
    for index in range(3):
        _seed_log(
            db,
            user_id=owner.id,
            username=owner_name,
            title=f"我的日志-{index}",
        )
    _seed_log(db, username=other_name, title="他人日志")

    r = client.get(
        f"{settings.API_V1_STR}/users/operation-logs",
        params={"skip": 0, "limit": 10},
        headers=owner_headers,
    )
    assert r.status_code == 200
    body = r.json()
    titles = [item["title"] for item in body["data"]]
    # 登录成功也会写入本人日志，因此总数包含登录记录
    assert [f"我的日志-{index}" for index in range(3)] == sorted(
        title for title in titles if title != "登录"
    )
    assert "他人日志" not in titles
    assert all(item["username"] == owner_name for item in body["data"])
    # 3 条业务日志 + 1 条登录成功日志
    assert body["count"] == 4
    assert len(titles) == 4

    # 分页参数生效
    paged = client.get(
        f"{settings.API_V1_STR}/users/operation-logs",
        params={"skip": 0, "limit": 1},
        headers=owner_headers,
    )
    assert paged.status_code == 200
    assert len(paged.json()["data"]) == 1
    assert paged.json()["count"] == 4


def test_read_my_operation_logs_requires_authentication(client: TestClient) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/operation-logs")
    assert r.status_code == 401


def test_options_preflight_is_not_audited(client: TestClient, db: Session) -> None:
    before = len(db.exec(select(OperationLog)).all())
    r = client.options(
        f"{settings.API_V1_STR}/roles/",
        headers={
            "Origin": settings.FRONTEND_HOST,
            "Access-Control-Request-Method": "POST",
        },
    )
    assert r.status_code in (200, 204)
    db.expire_all()
    assert len(db.exec(select(OperationLog)).all()) == before


def test_audit_write_failure_does_not_break_response(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    monkeypatch,
) -> None:
    def boom(**_kwargs: object) -> None:
        raise RuntimeError("audit storage down")

    monkeypatch.setattr(operation_log_crud, "create_operation_log", boom)
    r = client.post(
        f"{settings.API_V1_STR}/roles/",
        headers=superuser_token_headers,
        json={
            "name": f"容错角色{random_lower_string()[:8]}",
            "code": random_lower_string(),
        },
    )
    assert r.status_code == 201
