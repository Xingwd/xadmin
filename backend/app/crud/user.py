from typing import Any

from sqlmodel import Session, col, select

from app.core.security import get_password_hash
from app.models import User, UserCreate, UserUpdate, UserUpdateMe

# Dummy hash to use for timing attack prevention when user is not found
# This is an Argon2 hash of a random password, used to ensure constant-time comparison
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


def default_username(email: str) -> str:
    """Derive a valid username from an email when none was supplied."""
    return email if len(email) <= 50 else email[:50]


def _with_password_hash(data: dict[str, Any]) -> dict[str, Any]:
    password = data.pop("password", None)
    if password is not None:
        data["hashed_password"] = get_password_hash(password)
    return data


def create_user(*, session: Session, user_create: UserCreate) -> User:
    data = user_create.model_dump()
    if not data.get("username"):
        data["username"] = default_username(data["email"])
    data = _with_password_hash(data)
    # User 表模型带有 items 关系，dict 的 items 方法会干扰 SQLModel.model_validate
    db_obj = User(**data)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    # 可选字段显式传 null 时不覆盖唯一约束列
    for required_field in ("email", "username"):
        if required_field in user_data and user_data[required_field] is None:
            user_data.pop(required_field)
    extra_data = _with_password_hash(user_data)
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def update_user_me(*, session: Session, db_user: User, user_in: UserUpdateMe) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    for required_field in ("email",):
        if required_field in user_data and user_data[required_field] is None:
            user_data.pop(required_field)
    extra_data = _with_password_hash(user_data)
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(col(User.email) == email)
    return session.exec(statement).first()


def get_user_by_username(*, session: Session, username: str) -> User | None:
    statement = select(User).where(col(User.username) == username)
    return session.exec(statement).first()


def get_user_by_identifier(*, session: Session, identifier: str) -> User | None:
    """Look up a user by username or email, the two accepted login identifiers."""
    statement = select(User).where(
        (col(User.username) == identifier) | (col(User.email) == identifier)
    )
    return session.exec(statement).first()


def delete_user(*, session: Session, user: User) -> None:
    user.roles = []
    session.delete(user)
    session.commit()
