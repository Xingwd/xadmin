from datetime import UTC, date, datetime, time, timedelta
from typing import TypedDict
from uuid import UUID

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.core.security import create_access_token
from app.models.operation_log import OperationLog
from app.models.user import User
from tests.utils.user import create_random_user


class _BehaviorDay(TypedDict):
    date: str
    logins: int
    operations: int


class _MenuCount(TypedDict):
    menu: str
    count: int


class _UserHome(TypedDict):
    logins_1w: int
    previous_logins_1w: int
    logins_1m: int
    previous_logins_1m: int
    operations_1w: int
    previous_operations_1w: int
    operations_1m: int
    previous_operations_1m: int
    behavior_1w: list[_BehaviorDay]
    behavior_1m: list[_BehaviorDay]
    menus: list[_MenuCount]


def _headers(user: User) -> dict[str, str]:
    """Authenticate without hitting the login endpoint, so no log row is written."""
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def _today() -> date:
    return datetime.now(UTC).date()


def _day_start(days_ago: int) -> datetime:
    return datetime.combine(_today() - timedelta(days=days_ago), time.min, UTC)


def _iso_days(days: int) -> list[str]:
    today = _today()
    return [
        (today - timedelta(days=days - 1 - index)).isoformat() for index in range(days)
    ]


def _add_log(
    db: Session,
    *,
    user_id: UUID | None,
    created_at: datetime,
    request_path: str = "/api/v1/example",
    menu_code: str | None = None,
    response_status_code: int = 200,
) -> OperationLog:
    log = OperationLog(
        user_id=user_id,
        title="test",
        request_method="POST",
        request_path=request_path,
        menu_code=menu_code,
        response_status_code=response_status_code,
        created_at=created_at,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def _login_path() -> str:
    return f"{settings.API_V1_STR}/login/access-token"


def _read_home(client: TestClient, user: User) -> _UserHome:
    r = client.get(f"{settings.API_V1_STR}/users/home", headers=_headers(user))
    assert r.status_code == 200
    body: _UserHome = r.json()
    return body


def test_read_user_home_requires_authentication(client: TestClient) -> None:
    r = client.get(f"{settings.API_V1_STR}/users/home")
    assert r.status_code == 401


def test_read_user_home_empty_data(client: TestClient, db: Session) -> None:
    user = create_random_user(db)
    body = _read_home(client, user)
    assert body["logins_1w"] == 0
    assert body["previous_logins_1w"] == 0
    assert body["logins_1m"] == 0
    assert body["previous_logins_1m"] == 0
    assert body["operations_1w"] == 0
    assert body["previous_operations_1w"] == 0
    assert body["operations_1m"] == 0
    assert body["previous_operations_1m"] == 0
    assert body["behavior_1w"] == [
        {"date": day, "logins": 0, "operations": 0} for day in _iso_days(7)
    ]
    assert body["behavior_1m"] == [
        {"date": day, "logins": 0, "operations": 0} for day in _iso_days(30)
    ]
    assert body["menus"] == []


def test_read_user_home_counts_and_previous_period_windows(
    client: TestClient, db: Session
) -> None:
    user = create_random_user(db)
    login_path = _login_path()
    noon = time(hour=12)

    def at(days_ago: int) -> datetime:
        return datetime.combine(_today() - timedelta(days=days_ago), noon, UTC)

    # 1w window is today-6..today; previous 1w is today-13..today-7.
    for days_ago in (0, 6, 7, 13):
        _add_log(db, user_id=user.id, created_at=at(days_ago), request_path=login_path)
        _add_log(db, user_id=user.id, created_at=at(days_ago))
    # 1m window is today-29..today; previous 1m is today-59..today-30.
    for days_ago in (14, 29, 30, 59):
        _add_log(db, user_id=user.id, created_at=at(days_ago), request_path=login_path)
        _add_log(db, user_id=user.id, created_at=at(days_ago))

    body = _read_home(client, user)
    assert body["logins_1w"] == 2
    assert body["previous_logins_1w"] == 2
    assert body["logins_1m"] == 6
    assert body["previous_logins_1m"] == 2
    # Operations count every audit row, logins included.
    assert body["operations_1w"] == 4
    assert body["previous_operations_1w"] == 4
    assert body["operations_1m"] == 12
    assert body["previous_operations_1m"] == 4


def test_read_user_home_behavior_series_zero_fills_days(
    client: TestClient, db: Session
) -> None:
    user = create_random_user(db)
    noon = time(hour=12)

    def at(days_ago: int) -> datetime:
        return datetime.combine(_today() - timedelta(days=days_ago), noon, UTC)

    _add_log(db, user_id=user.id, created_at=at(0), request_path=_login_path())
    _add_log(db, user_id=user.id, created_at=at(0))
    _add_log(db, user_id=user.id, created_at=at(2))
    _add_log(db, user_id=user.id, created_at=at(20), request_path=_login_path())
    _add_log(db, user_id=user.id, created_at=at(20))

    body = _read_home(client, user)
    behavior_1w = body["behavior_1w"]
    behavior_1m = body["behavior_1m"]
    assert isinstance(behavior_1w, list)
    assert isinstance(behavior_1m, list)
    assert [item["date"] for item in behavior_1w] == _iso_days(7)
    assert [item["date"] for item in behavior_1m] == _iso_days(30)

    today_row = behavior_1w[-1]
    assert today_row == {"date": _iso_days(7)[-1], "logins": 1, "operations": 2}
    two_days_ago = behavior_1w[-3]
    assert two_days_ago == {"date": _iso_days(7)[-3], "logins": 0, "operations": 1}
    # The older row appears in the 1m series only.
    assert behavior_1w[0] == {"date": _iso_days(7)[0], "logins": 0, "operations": 0}
    assert behavior_1m[-21] == {
        "date": _iso_days(30)[-21],
        "logins": 1,
        "operations": 2,
    }


def test_read_user_home_menus_rank_successful_30d_operations(
    client: TestClient, db: Session
) -> None:
    user = create_random_user(db)
    noon = time(hour=12)

    def at(days_ago: int) -> datetime:
        return datetime.combine(_today() - timedelta(days=days_ago), noon, UTC)

    for _ in range(3):
        _add_log(db, user_id=user.id, created_at=at(1), menu_code="system.users")
    for _ in range(2):
        _add_log(db, user_id=user.id, created_at=at(1), menu_code="system.roles")
    _add_log(db, user_id=user.id, created_at=at(1), menu_code="system.menus")
    # Failed status codes, rows outside the 30-day window, and rows without a
    # menu code do not count.
    _add_log(
        db,
        user_id=user.id,
        created_at=at(1),
        menu_code="system.menus",
        response_status_code=403,
    )
    _add_log(db, user_id=user.id, created_at=at(35), menu_code="system.menus")
    _add_log(db, user_id=user.id, created_at=at(1), menu_code=None)

    body = _read_home(client, user)
    assert body["menus"] == [
        {"menu": "system.users", "count": 3},
        {"menu": "system.roles", "count": 2},
        {"menu": "system.menus", "count": 1},
    ]


def test_read_user_home_menus_limit(client: TestClient, db: Session) -> None:
    user = create_random_user(db)
    created_at = datetime.combine(_today(), time(hour=12), UTC)
    for index in range(settings.HOME_FEATURE_LIMIT + 2):
        _add_log(db, user_id=user.id, created_at=created_at, menu_code=f"menu.{index}")

    body = _read_home(client, user)
    assert len(body["menus"]) == settings.HOME_FEATURE_LIMIT


def test_read_user_home_only_includes_own_data(client: TestClient, db: Session) -> None:
    user = create_random_user(db)
    other = create_random_user(db)
    created_at = datetime.combine(_today(), time(hour=12), UTC)
    _add_log(db, user_id=other.id, created_at=created_at, request_path=_login_path())
    _add_log(db, user_id=other.id, created_at=created_at, menu_code="system.users")

    body = _read_home(client, user)
    assert body["logins_1w"] == 0
    assert body["operations_1w"] == 0
    assert body["menus"] == []


def test_read_user_home_requires_authentication_only(
    client: TestClient, db: Session
) -> None:
    user = create_random_user(db)
    assert user.roles == []
    r = client.get(f"{settings.API_V1_STR}/users/home", headers=_headers(user))
    assert r.status_code == 200
