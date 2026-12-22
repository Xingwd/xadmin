"""Add operation_log table

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-12-22 00:00:00.000000

Create the audit log table written by the write-operation middleware. The user
columns are plain snapshots (no foreign keys) so deleting a user never removes
or blocks its operation history. Constraint and index names are explicit
because the project does not define a SQLAlchemy naming convention.
"""

import sqlalchemy as sa
import sqlmodel.sql.sqltypes
from alembic import op

# revision identifiers, used by Alembic.
revision = "b3c4d5e6f7a8"
down_revision = "a2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "operation_log",
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "user_email", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True
        ),
        sa.Column(
            "permission_code", sqlmodel.sql.sqltypes.AutoString(), nullable=True
        ),
        sa.Column("menu_code", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("request_method", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("request_path", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "request_query_params", sqlmodel.sql.sqltypes.AutoString(), nullable=True
        ),
        sa.Column("response_status_code", sa.Integer(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_operation_log"),
    )
    op.create_index(
        "ix_operation_log_user_id", "operation_log", ["user_id"], unique=False
    )
    op.create_index(
        "ix_operation_log_user_email", "operation_log", ["user_email"], unique=False
    )
    op.create_index(
        "ix_operation_log_permission_code",
        "operation_log",
        ["permission_code"],
        unique=False,
    )
    op.create_index(
        "ix_operation_log_menu_code", "operation_log", ["menu_code"], unique=False
    )
    op.create_index(
        "ix_operation_log_title", "operation_log", ["title"], unique=False
    )
    op.create_index(
        "ix_operation_log_created_at",
        "operation_log",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_operation_log_created_at", table_name="operation_log")
    op.drop_index("ix_operation_log_title", table_name="operation_log")
    op.drop_index("ix_operation_log_menu_code", table_name="operation_log")
    op.drop_index("ix_operation_log_permission_code", table_name="operation_log")
    op.drop_index("ix_operation_log_user_email", table_name="operation_log")
    op.drop_index("ix_operation_log_user_id", table_name="operation_log")
    op.drop_table("operation_log")
