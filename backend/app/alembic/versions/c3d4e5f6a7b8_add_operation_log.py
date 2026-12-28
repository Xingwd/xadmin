"""Add operation_log table

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-28 12:00:00.000000

Adds the ``operation_log`` table recorded by the audit middleware for
permission-protected write requests and successful logins.
"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = 'c3d4e5f6a7b8'
down_revision = 'b2c3d4e5f6a7'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'operation_log',
        sa.Column('user_id', sa.Uuid(), nullable=True),
        sa.Column('username', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column('permission_code', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column('menu_code', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column('title', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column('request_method', sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column('request_path', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('request_query_params', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('response_status_code', sa.Integer(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_operation_log_created_at'), 'operation_log', ['created_at'], unique=False)
    op.create_index(op.f('ix_operation_log_menu_code'), 'operation_log', ['menu_code'], unique=False)
    op.create_index(op.f('ix_operation_log_permission_code'), 'operation_log', ['permission_code'], unique=False)
    op.create_index(op.f('ix_operation_log_request_method'), 'operation_log', ['request_method'], unique=False)
    op.create_index(op.f('ix_operation_log_request_path'), 'operation_log', ['request_path'], unique=False)
    op.create_index(op.f('ix_operation_log_response_status_code'), 'operation_log', ['response_status_code'], unique=False)
    op.create_index(op.f('ix_operation_log_title'), 'operation_log', ['title'], unique=False)
    op.create_index(op.f('ix_operation_log_user_id'), 'operation_log', ['user_id'], unique=False)
    op.create_index(op.f('ix_operation_log_username'), 'operation_log', ['username'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_operation_log_username'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_user_id'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_title'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_response_status_code'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_request_path'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_request_method'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_permission_code'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_menu_code'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_created_at'), table_name='operation_log')
    op.drop_table('operation_log')
