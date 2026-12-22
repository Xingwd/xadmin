from sqlalchemy import Uuid
from sqlmodel import SQLModel

from app.models.menu import Menu
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User


def test_all_tables_have_explicit_names() -> None:
    expected = {
        "user",
        "role",
        "permission",
        "menu",
        "role_permission",
        "user_role",
        "operation_log",
    }
    assert set(SQLModel.metadata.tables) == expected
    for table in SQLModel.metadata.tables.values():
        assert table.name


def test_primary_keys_are_uuid() -> None:
    for table in SQLModel.metadata.tables.values():
        pk_columns = list(table.primary_key.columns)
        assert pk_columns, f"{table.name} has no primary key"
        for column in pk_columns:
            assert isinstance(column.type, Uuid), (
                f"{table.name}.{column.name} primary key must be UUID"
            )


def test_user_is_identified_by_email() -> None:
    columns = SQLModel.metadata.tables[User.__tablename__].columns
    assert "email" in columns
    assert "username" not in columns
    assert columns["email"].unique


def test_rbac_relationships_use_grants_and_roles() -> None:
    assert User.__tablename__ == "user"
    assert Role.__tablename__ == "role"
    assert Permission.__tablename__ == "permission"
    assert Menu.__tablename__ == "menu"

    role_permission = SQLModel.metadata.tables["role_permission"]
    assert {"role_id", "permission_id"} <= set(role_permission.columns.keys())
    user_role = SQLModel.metadata.tables["user_role"]
    assert {"user_id", "role_id"} <= set(user_role.columns.keys())


def test_menu_entity_columns_and_foreign_keys() -> None:
    columns = SQLModel.metadata.tables[Menu.__tablename__].columns
    assert {
        "parent_id",
        "code",
        "title",
        "path",
        "icon",
        "menu_item_type",
        "url",
        "component",
        "weight",
        "status",
        "visibility_permission_id",
    } <= set(columns.keys())
    assert columns["parent_id"].nullable
    assert columns["visibility_permission_id"].nullable
    assert columns["visibility_permission_id"].foreign_keys
    assert (
        next(iter(columns["visibility_permission_id"].foreign_keys)).target_fullname
        == "permission.id"
    )
    assert columns["parent_id"].foreign_keys
    assert next(iter(columns["parent_id"].foreign_keys)).target_fullname == "menu.id"


def test_operation_log_columns_are_snapshots_without_foreign_keys() -> None:
    from app.models.operation_log import OperationLog

    columns = SQLModel.metadata.tables[OperationLog.__tablename__].columns
    assert {
        "user_id",
        "user_email",
        "permission_code",
        "menu_code",
        "title",
        "request_method",
        "request_path",
        "request_query_params",
        "response_status_code",
        "created_at",
    } <= set(columns.keys())
    assert columns["user_email"].nullable
    assert columns["user_id"].nullable
    assert not columns["user_email"].foreign_keys
    assert not columns["user_id"].foreign_keys
