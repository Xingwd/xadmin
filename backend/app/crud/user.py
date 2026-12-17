from collections.abc import Sequence
from typing import Any

from sqlmodel import Session, col, select

from app.core.security import get_password_hash, verify_password
from app.crud.common import paginate_model, quick_search_clause
from app.models.query import OrderDirection, PaginationParams
from app.models.user import (
    User,
    UserCreate,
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
    user_data = user_in.model_dump(exclude_unset=True, exclude_none=True)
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
