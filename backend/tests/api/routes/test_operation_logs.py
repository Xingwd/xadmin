import time
import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.crud import operation_log as crud
from app.models.operation_log import OperationLog, OperationLogCreate
from tests.utils.operation_log import create_random_operation_log
from tests.utils.utils import random_lower_string


def test_read_operation_log(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    operation_log = create_random_operation_log(username=settings.FIRST_SUPERUSER)
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/{operation_log.id}",
        headers=superuser_token_headers,
    )

    assert r.status_code == 200
    data = r.json()
    assert data["id"] == str(operation_log.id)


def test_read_operation_log_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    msg = r.json()
    assert msg["detail"] == "Operation log not found"


def test_read_operation_log_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    operation_log = create_random_operation_log(username=settings.FIRST_SUPERUSER)
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/{operation_log.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    msg = r.json()
    assert msg["detail"] == "Not enough permissions"


def test_read_operation_logs(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    create_random_operation_log(username=settings.FIRST_SUPERUSER)
    create_random_operation_log(username=settings.FIRST_SUPERUSER)
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["data"]) >= 2


def test_read_operation_logs_with_quick_search(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    prefix = random_lower_string()[:12]
    matching_log = crud.create_operation_log(
        OperationLogCreate(username=settings.FIRST_SUPERUSER, title=f"{prefix}_match")
    )
    crud.create_operation_log(
        OperationLogCreate(
            username=settings.FIRST_SUPERUSER, title=random_lower_string()
        )
    )

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"quick_search": prefix},
        headers=superuser_token_headers,
    )

    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["data"][0]["id"] == str(matching_log.id)


def test_read_operation_logs_with_common_search(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    prefix = random_lower_string()[:12]
    matching_log = crud.create_operation_log(
        OperationLogCreate(
            username=f"{prefix}_user",
            title=f"{prefix}_match",
            response_status_code=500,
        )
    )
    crud.create_operation_log(
        OperationLogCreate(
            username=f"{prefix}_user",
            title=f"{prefix}_other",
            response_status_code=200,
        )
    )

    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={
            "quick_search": prefix,
            "common_search": '[{"field":"response_status_code","value":500,"operator":"eq"}]',
        },
        headers=superuser_token_headers,
    )

    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["data"][0]["id"] == str(matching_log.id)


def test_read_operation_logs_with_order_params(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    create_random_operation_log(username=settings.FIRST_SUPERUSER)
    time.sleep(1)
    create_random_operation_log(username=settings.FIRST_SUPERUSER)
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"order_by": "created_at", "order_direction": "asc"},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["data"]) >= 2
    assert data["data"][0]["created_at"] <= data["data"][-1]["created_at"]


def test_read_operation_logs_with_error_order_params(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/operation-logs/",
        params={"order_by": random_lower_string()},
        headers=superuser_token_headers,
    )
    assert r.status_code == 400
    msg = r.json()
    assert msg["detail"] == "Invalid order field"


def test_delete_operation_log(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    operation_log = create_random_operation_log(username=settings.FIRST_SUPERUSER)
    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/{operation_log.id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    msg = r.json()
    assert msg["message"] == "Operation log deleted successfully"


def test_delete_operation_log_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    msg = r.json()
    assert msg["detail"] == "Operation log not found"


def test_delete_operation_log_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    operation_log = create_random_operation_log(username=settings.FIRST_SUPERUSER)
    r = client.delete(
        f"{settings.API_V1_STR}/operation-logs/{operation_log.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    msg = r.json()
    assert msg["detail"] == "Not enough permissions"


def test_operation_log_submit(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    menu_code = "home"
    r = client.post(
        f"{settings.API_V1_STR}/operation-logs/submit",
        params={"menu_code": menu_code},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    msg = r.json()
    assert msg["message"] == f"Operation log for {menu_code} generated successfully"

    db.expire_all()
    logs = db.exec(
        select(OperationLog).where(
            OperationLog.request_path == f"{settings.API_V1_STR}/operation-logs/submit"
        )
    ).all()
    # 接口自行写日志，中间件不应重复记录
    assert len(logs) == 1
    assert logs[0].menu_code == menu_code
    assert logs[0].title == "主页"


def test_operation_log_submit_unknown_menu(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/operation-logs/submit",
        params={"menu_code": random_lower_string()},
        headers=superuser_token_headers,
    )
    assert r.status_code == 404


def test_operation_log_submit_hidden_menu_is_forbidden(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/operation-logs/submit",
        params={"menu_code": "system.users"},
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403


def test_permission_route_is_audited(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/", headers=superuser_token_headers)
    assert r.status_code == 200

    db.expire_all()
    log = db.exec(
        select(OperationLog)
        .where(
            OperationLog.request_path == f"{settings.API_V1_STR}/users/",
            OperationLog.request_method == "GET",
        )
        .order_by(OperationLog.created_at.desc())  # type: ignore[union-attr]
    ).first()
    assert log is not None
    assert log.permission_code == "system:user:read"
    assert log.menu_code == "system.users"
    assert log.title == "查看用户"


def test_auth_only_route_is_audited_by_decorator(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=superuser_token_headers)
    assert r.status_code == 200

    db.expire_all()
    log = db.exec(
        select(OperationLog)
        .where(
            OperationLog.request_path == f"{settings.API_V1_STR}/users/me",
            OperationLog.request_method == "GET",
        )
        .order_by(OperationLog.created_at.desc())  # type: ignore[union-attr]
    ).first()
    assert log is not None
    assert log.title == "查看个人信息"
    assert log.permission_code is None


def test_unaudited_routes_are_not_logged(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    assert client.get(f"{settings.API_V1_STR}/utils/health-check/").status_code == 200
    assert (
        client.get(
            f"{settings.API_V1_STR}/menus/options", headers=superuser_token_headers
        ).status_code
        == 200
    )

    db.expire_all()
    logs = db.exec(
        select(OperationLog).where(
            OperationLog.request_path.in_(
                [
                    f"{settings.API_V1_STR}/utils/health-check/",
                    f"{settings.API_V1_STR}/menus/options",
                ]
            )
        )
    ).all()
    assert logs == []


def test_denied_permission_route_is_audited(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/", headers=normal_user_token_headers)
    assert r.status_code == 403

    db.expire_all()
    log = db.exec(
        select(OperationLog)
        .where(
            OperationLog.request_path == f"{settings.API_V1_STR}/users/",
            OperationLog.response_status_code == 403,
        )
        .order_by(OperationLog.created_at.desc())  # type: ignore[union-attr]
    ).first()
    assert log is not None
    assert log.permission_code == "system:user:read"
    assert log.title == "查看用户"
