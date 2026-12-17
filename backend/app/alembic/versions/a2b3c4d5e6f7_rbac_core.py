"""Canonical RBAC core

Revision ID: a2b3c4d5e6f7
Revises: 0e5c9f31a2b7
Create Date: 2026-12-17 00:00:00.000000

Rework ``user`` to the email-identified UUID model and introduce the canonical
RBAC tables (permission, role, role_permission, user_role) plus the display-only
menu entity. Constraint names are explicit because the project does not define
a SQLAlchemy naming convention.
"""

import sqlalchemy as sa
import sqlmodel.sql.sqltypes
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "a2b3c4d5e6f7"
down_revision = "0e5c9f31a2b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE permissionorigin AS ENUM ('system', 'custom')")
    op.execute("CREATE TYPE rolestatus AS ENUM ('enabled', 'disabled')")
    op.execute("CREATE TYPE usersource AS ENUM ('system', 'signup')")
    op.execute("CREATE TYPE menuitemtype AS ENUM ('tab', 'iframe', 'link')")

    # Rebuild the user table so every column matches the new model.
    op.drop_table("user")
    op.create_table(
        "user",
        sa.Column(
            "email", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_superuser", sa.Boolean(), nullable=False),
        sa.Column(
            "full_name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True
        ),
        sa.Column(
            "source",
            postgresql.ENUM("system", "signup", name="usersource", create_type=False),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("hashed_password", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user"),
    )
    op.create_index("ix_user_email", "user", ["email"], unique=True)
    op.create_index("ix_user_is_active", "user", ["is_active"], unique=False)
    op.create_index("ix_user_is_superuser", "user", ["is_superuser"], unique=False)
    op.create_index("ix_user_last_login_at", "user", ["last_login_at"], unique=False)

    op.create_table(
        "permission",
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("menu_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "origin",
            postgresql.ENUM(
                "system", "custom", name="permissionorigin", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_permission"),
    )
    op.create_index("ix_permission_code", "permission", ["code"], unique=True)
    op.create_index("ix_permission_menu_id", "permission", ["menu_id"], unique=False)
    op.create_index("ix_permission_origin", "permission", ["origin"], unique=False)
    op.create_index(
        "ix_permission_is_active", "permission", ["is_active"], unique=False
    )

    op.create_table(
        "role",
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "enabled", "disabled", name="rolestatus", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("sort", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_role"),
    )
    op.create_index("ix_role_code", "role", ["code"], unique=True)
    op.create_index("ix_role_status", "role", ["status"], unique=False)

    op.create_table(
        "menu",
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("path", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("icon", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "menu_item_type",
            postgresql.ENUM(
                "tab", "iframe", "link", name="menuitemtype", create_type=False
            ),
            nullable=True,
        ),
        sa.Column("url", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("component", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("remark", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("cache", sa.Boolean(), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False),
        sa.Column("status", sa.Boolean(), nullable=False),
        sa.Column("visibility_permission_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["menu.id"],
            name="fk_menu_parent_id_menu",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["visibility_permission_id"],
            ["permission.id"],
            name="fk_menu_visibility_permission_id_permission",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_menu"),
    )
    op.create_index("ix_menu_code", "menu", ["code"], unique=True)
    op.create_index("ix_menu_parent_id", "menu", ["parent_id"], unique=False)
    op.create_index("ix_menu_status", "menu", ["status"], unique=False)
    op.create_index(
        "ix_menu_visibility_permission_id",
        "menu",
        ["visibility_permission_id"],
        unique=False,
    )

    op.create_table(
        "role_permission",
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("permission_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["role.id"],
            name="fk_role_permission_role_id_role",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permission.id"],
            name="fk_role_permission_permission_id_permission",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("role_id", "permission_id", name="pk_role_permission"),
    )

    op.create_table(
        "user_role",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name="fk_user_role_user_id_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["role.id"],
            name="fk_user_role_role_id_role",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "role_id", name="pk_user_role"),
    )


def downgrade() -> None:
    raise NotImplementedError(
        "Canonical RBAC 是一次破坏式模型重建，不支持回滚"
    )
