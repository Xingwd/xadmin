"""initialize models

Revision ID: 638939984ef6
Revises:
Create Date: 2025-03-21 15:21:24.864299

Canonical RBAC reset: menus, permissions, roles, and their links replace the
single ``rule`` tree. This migration intentionally drops all existing data; see
docs/adr/0001-canonical-rbac.md.
"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = '638939984ef6'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('user',
    sa.Column('username', sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('is_superuser', sa.Boolean(), nullable=False),
    sa.Column('full_name', sqlmodel.sql.sqltypes.AutoString(length=50), nullable=True),
    sa.Column('source', sa.Enum('system', 'signup', name='usersource'), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('hashed_password', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('last_login_at', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_user_full_name'), 'user', ['full_name'], unique=False)
    op.create_index(op.f('ix_user_is_active'), 'user', ['is_active'], unique=False)
    op.create_index(op.f('ix_user_is_superuser'), 'user', ['is_superuser'], unique=False)
    op.create_index(op.f('ix_user_last_login_at'), 'user', ['last_login_at'], unique=False)
    op.create_index(op.f('ix_user_username'), 'user', ['username'], unique=True)

    op.create_table('role',
    sa.Column('name', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('code', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('description', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('status', sa.Enum('enabled', 'disabled', name='rolestatus'), nullable=False),
    sa.Column('sort', sa.Integer(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_role_code'), 'role', ['code'], unique=True)
    op.create_index(op.f('ix_role_status'), 'role', ['status'], unique=False)

    op.create_table('permission',
    sa.Column('code', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('title', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('description', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('menu_id', sa.Integer(), nullable=True),
    sa.Column('origin', sa.Enum('system', 'custom', name='permissionorigin'), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_permission_code'), 'permission', ['code'], unique=True)
    op.create_index(op.f('ix_permission_is_active'), 'permission', ['is_active'], unique=False)
    op.create_index(op.f('ix_permission_menu_id'), 'permission', ['menu_id'], unique=False)
    op.create_index(op.f('ix_permission_origin'), 'permission', ['origin'], unique=False)

    op.create_table('menu',
    sa.Column('parent_id', sa.Integer(), nullable=True),
    sa.Column('code', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('title', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('path', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('icon', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('menu_item_type', sa.Enum('tab', 'iframe', 'link', name='menuitemtype'), nullable=True),
    sa.Column('url', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('component', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('remark', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('cache', sa.Boolean(), nullable=False),
    sa.Column('weight', sa.Integer(), nullable=False),
    sa.Column('status', sa.Boolean(), nullable=False),
    sa.Column('visibility_permission_id', sa.Integer(), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['parent_id'], ['menu.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['visibility_permission_id'], ['permission.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_menu_code'), 'menu', ['code'], unique=True)
    op.create_index(op.f('ix_menu_parent_id'), 'menu', ['parent_id'], unique=False)
    op.create_index(op.f('ix_menu_status'), 'menu', ['status'], unique=False)
    op.create_index(op.f('ix_menu_visibility_permission_id'), 'menu', ['visibility_permission_id'], unique=False)

    op.create_table('role_permission',
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('permission_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['role_id'], ['role.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['permission_id'], ['permission.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('role_id', 'permission_id')
    )
    op.create_table('user_role',
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['role_id'], ['role.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'role_id')
    )

    op.create_table('operation_log',
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('username', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('permission_code', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('menu_code', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('title', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('request_method', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('request_path', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('request_query_params', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('response_status_code', sa.Integer(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_operation_log_created_at'), 'operation_log', ['created_at'], unique=False)
    op.create_index(op.f('ix_operation_log_menu_code'), 'operation_log', ['menu_code'], unique=False)
    op.create_index(op.f('ix_operation_log_permission_code'), 'operation_log', ['permission_code'], unique=False)
    op.create_index(op.f('ix_operation_log_title'), 'operation_log', ['title'], unique=False)
    op.create_index(op.f('ix_operation_log_user_id'), 'operation_log', ['user_id'], unique=False)
    op.create_index(op.f('ix_operation_log_username'), 'operation_log', ['username'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_operation_log_username'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_user_id'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_title'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_permission_code'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_menu_code'), table_name='operation_log')
    op.drop_index(op.f('ix_operation_log_created_at'), table_name='operation_log')
    op.drop_table('operation_log')
    op.drop_table('user_role')
    op.drop_table('role_permission')
    op.drop_index(op.f('ix_menu_visibility_permission_id'), table_name='menu')
    op.drop_index(op.f('ix_menu_status'), table_name='menu')
    op.drop_index(op.f('ix_menu_parent_id'), table_name='menu')
    op.drop_index(op.f('ix_menu_code'), table_name='menu')
    op.drop_table('menu')
    op.drop_index(op.f('ix_permission_origin'), table_name='permission')
    op.drop_index(op.f('ix_permission_menu_id'), table_name='permission')
    op.drop_index(op.f('ix_permission_is_active'), table_name='permission')
    op.drop_index(op.f('ix_permission_code'), table_name='permission')
    op.drop_table('permission')
    op.drop_index(op.f('ix_role_status'), table_name='role')
    op.drop_index(op.f('ix_role_code'), table_name='role')
    op.drop_table('role')
    op.drop_index(op.f('ix_user_username'), table_name='user')
    op.drop_index(op.f('ix_user_last_login_at'), table_name='user')
    op.drop_index(op.f('ix_user_is_superuser'), table_name='user')
    op.drop_index(op.f('ix_user_is_active'), table_name='user')
    op.drop_index(op.f('ix_user_full_name'), table_name='user')
    op.drop_table('user')
