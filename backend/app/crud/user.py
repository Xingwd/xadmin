from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import Session, col, func, select

from app.core.config import settings
from app.core.security import (
    LOGIN_ACCESS_TOKEN_PATH,
    get_password_hash,
    verify_password,
)
from app.crud.common import paginate_model, quick_search_clause
from app.models.operation_log import OperationLog
from app.models.query import OrderDirection, PaginationParams
from app.models.user import (
    User,
    UserBehaviorDay,
    UserCreate,
    UserHome,
    UserMenuCount,
    UserPublic,
    UsersPublic,
    UserUpdate,
    UserUpdateMe,
)


def create_user(*, session: Session, user_create: UserCreate) -> User:
    db_obj = User.model_validate(
        user_create,
        update={"hashed_password": get_password_hash(user_create.password)},
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> User:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data: dict[str, Any] = {}
    if "password" in user_data:
        password = user_data.pop("password")
        extra_data["hashed_password"] = get_password_hash(password)
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def update_user_me(*, session: Session, db_user: User, user_in: UserUpdateMe) -> User:
    # exclude_unset：允许显式 null 清空 full_name；exclude_none 会把 null 当「未提供」吞掉。
    user_data = user_in.model_dump(exclude_unset=True)
    # email 是唯一标识，不能清空；传 null 时保持原值。
    if user_data.get("email") is None:
        user_data.pop("email", None)
    db_user.sqlmodel_update(user_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(col(User.email) == email)
    return session.exec(statement).first()


def delete_user(*, session: Session, user: User) -> None:
    user.roles = []
    session.delete(user)
    session.commit()


def get_users(
    *,
    session: Session,
    pagination: PaginationParams,
    order_by: str,
    order_direction: OrderDirection,
    quick_search: str | None = None,
) -> UsersPublic:
    where_clause = quick_search_clause(
        [col(User.email), col(User.full_name)], quick_search
    )
    users, count = paginate_model(
        session=session,
        model=User,
        where_clause=where_clause,
        order_by=order_by,
        order_direction=order_direction,
        pagination=pagination,
    )
    return UsersPublic(
        data=[UserPublic.model_validate(user) for user in users], count=count
    )


LOGIN_REQUEST_PATH = f"{settings.API_V1_STR}{LOGIN_ACCESS_TOKEN_PATH}"


def _utc_day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, UTC)


def _user_window_clause(
    *, user_id: UUID, start: datetime, end: datetime
) -> tuple[ColumnElement[bool], ColumnElement[bool], ColumnElement[bool]]:
    """WHERE clauses for one user's half-open UTC window ``[start, end)``."""
    return (
        col(OperationLog.user_id) == user_id,
        col(OperationLog.created_at) >= start,
        col(OperationLog.created_at) < end,
    )


def _count_window(
    *, session: Session, user_id: UUID, start: datetime, end: datetime
) -> tuple[int, int]:
    """Return ``(logins, operations)`` for one half-open UTC window."""
    statement = select(
        func.count().label("operations"),
        func.count()
        .filter(col(OperationLog.request_path) == LOGIN_REQUEST_PATH)
        .label("logins"),
    ).where(*_user_window_clause(user_id=user_id, start=start, end=end))
    operations, logins = session.exec(statement).one()
    return int(logins), int(operations)


def _daily_behavior(
    *, session: Session, user_id: UUID, start: datetime, end: datetime
) -> dict[date, tuple[int, int]]:
    """Return ``{utc_day: (logins, operations)}`` for one half-open UTC window."""
    day_expr = func.date(func.timezone("UTC", col(OperationLog.created_at)))
    statement = (
        select(
            day_expr.label("day"),
            func.count()
            .filter(col(OperationLog.request_path) == LOGIN_REQUEST_PATH)
            .label("logins"),
            func.count().label("operations"),
        )
        .where(*_user_window_clause(user_id=user_id, start=start, end=end))
        .group_by(day_expr)
    )
    return {
        day: (int(logins), int(operations))
        for day, logins, operations in session.exec(statement).all()
    }


def _zero_filled_behavior(
    *, today: date, days: int, daily: dict[date, tuple[int, int]]
) -> list[UserBehaviorDay]:
    behavior: list[UserBehaviorDay] = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        logins, operations = daily.get(day, (0, 0))
        behavior.append(UserBehaviorDay(date=day, logins=logins, operations=operations))
    return behavior


def get_user_home(*, session: Session, user: User) -> UserHome:
    """Aggregate the current user's own dashboard statistics from audit logs.

    Windows are half-open UTC day ranges matching the legacy dashboard:
    1w = today-6..today, previous 1w = today-13..today-7, 1m = today-29..today,
    previous 1m = today-59..today-30. Login rows are identified by the login
    endpoint path; operations count every audit row (logins included).
    """
    today = datetime.now(UTC).date()
    tomorrow_start = _utc_day_start(today + timedelta(days=1))

    logins_1w, operations_1w = _count_window(
        session=session,
        user_id=user.id,
        start=_utc_day_start(today - timedelta(days=6)),
        end=tomorrow_start,
    )
    previous_logins_1w, previous_operations_1w = _count_window(
        session=session,
        user_id=user.id,
        start=_utc_day_start(today - timedelta(days=13)),
        end=_utc_day_start(today - timedelta(days=6)),
    )
    logins_1m, operations_1m = _count_window(
        session=session,
        user_id=user.id,
        start=_utc_day_start(today - timedelta(days=29)),
        end=tomorrow_start,
    )
    previous_logins_1m, previous_operations_1m = _count_window(
        session=session,
        user_id=user.id,
        start=_utc_day_start(today - timedelta(days=59)),
        end=_utc_day_start(today - timedelta(days=29)),
    )

    daily = _daily_behavior(
        session=session,
        user_id=user.id,
        start=_utc_day_start(today - timedelta(days=29)),
        end=tomorrow_start,
    )
    behavior_1m = _zero_filled_behavior(today=today, days=30, daily=daily)
    behavior_1w = behavior_1m[-7:]

    menus_statement: Any = (
        select(
            col(OperationLog.menu_code).label("menu"),
            func.count().label("count"),
        )
        .where(
            *_user_window_clause(
                user_id=user.id,
                start=_utc_day_start(today - timedelta(days=29)),
                end=tomorrow_start,
            ),
            col(OperationLog.menu_code).is_not(None),
            col(OperationLog.response_status_code) >= 200,
            col(OperationLog.response_status_code) < 300,
        )
        .group_by(col(OperationLog.menu_code))
        .order_by(func.count().desc(), col(OperationLog.menu_code).asc())
        .limit(settings.HOME_FEATURE_LIMIT)
    )
    menus = [
        UserMenuCount(menu=menu, count=int(count))
        for menu, count in session.exec(menus_statement).all()
    ]

    return UserHome(
        logins_1w=logins_1w,
        previous_logins_1w=previous_logins_1w,
        logins_1m=logins_1m,
        previous_logins_1m=previous_logins_1m,
        operations_1w=operations_1w,
        previous_operations_1w=previous_operations_1w,
        operations_1m=operations_1m,
        previous_operations_1m=previous_operations_1m,
        behavior_1w=behavior_1w,
        behavior_1m=behavior_1m,
        menus=menus,
    )


# Dummy hash to use for timing attack prevention when user is not found
# This is an Argon2 hash of a random password, used to ensure constant-time comparison
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


def authenticate(*, session: Session, email: str, password: str) -> User | None:
    db_user = get_user_by_email(session=session, email=email)
    if not db_user:
        verify_password(password, DUMMY_HASH)
        return None
    verified, updated_password_hash = verify_password(password, db_user.hashed_password)
    if not verified:
        return None
    if updated_password_hash:
        db_user.hashed_password = updated_password_hash
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
    return db_user


__all__: Sequence[str] = [
    "DUMMY_HASH",
    "authenticate",
    "create_user",
    "delete_user",
    "get_user_by_email",
    "get_users",
    "update_user",
    "update_user_me",
]
