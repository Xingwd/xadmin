"""Add canonical RBAC tables and user profile fields

Revision ID: b2c3d4e5f6a7
Revises: fe56fa70289e
Create Date: 2026-12-25 12:00:00.000000

Introduces ``role``, ``permission``, ``menu``, ``role_permission`` and
``user_role`` (ADR-0001), and extends ``user`` with ``username``, ``nickname``,
``avatar``, ``mobile`` and ``motto`` while keeping ``email``.
"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = 'b2c3d4e5f6a7'
down_revision = 'fe56fa70289e'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'role',
        sa.Column('name', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('code', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('description', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('status', sa.Enum('enabled', 'disabled', name='rolestatus'), nullable=False),
        sa.Column('sort', sa.Integer(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_role_code'), 'role', ['code'], unique=True)
    op.create_index(op.f('ix_role_status'), 'role', ['status'], unique=False)

    op.create_table(
        'permission',
        sa.Column('code', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('title', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('description', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('menu_id', sa.Uuid(), nullable=True),
        sa.Column('origin', sa.Enum('system', 'custom', name='permissionorigin'), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_permission_code'), 'permission', ['code'], unique=True)
    op.create_index(op.f('ix_permission_is_active'), 'permission', ['is_active'], unique=False)
    op.create_index(op.f('ix_permission_menu_id'), 'permission', ['menu_id'], unique=False)
    op.create_index(op.f('ix_permission_origin'), 'permission', ['origin'], unique=False)

    op.create_table(
        'menu',
        sa.Column('parent_id', sa.Uuid(), nullable=True),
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
        sa.Column('visibility_permission_id', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['parent_id'], ['menu.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['visibility_permission_id'], ['permission.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_menu_code'), 'menu', ['code'], unique=True)
    op.create_index(op.f('ix_menu_parent_id'), 'menu', ['parent_id'], unique=False)
    op.create_index(op.f('ix_menu_status'), 'menu', ['status'], unique=False)
    op.create_index(op.f('ix_menu_visibility_permission_id'), 'menu', ['visibility_permission_id'], unique=False)

    op.create_table(
        'role_permission',
        sa.Column('role_id', sa.Uuid(), nullable=False),
        sa.Column('permission_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['role_id'], ['role.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['permission_id'], ['permission.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('role_id', 'permission_id'),
    )
    op.create_table(
        'user_role',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('role_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['role_id'], ['role.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'role_id'),
    )

    op.add_column('user', sa.Column('username', sqlmodel.sql.sqltypes.AutoString(length=50), nullable=True))
    op.add_column('user', sa.Column('nickname', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True))
    op.add_column('user', sa.Column('avatar', sqlmodel.sql.sqltypes.AutoString(length=500), nullable=True))
    op.add_column('user', sa.Column('mobile', sqlmodel.sql.sqltypes.AutoString(length=30), nullable=True))
    op.add_column('user', sa.Column('motto', sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True))
    op.execute('UPDATE "user" SET username = LEFT(email, 50) WHERE username IS NULL')
    # 长邮箱截断后可能重名；冲突行改用带 id 后缀的唯一值，保证唯一索引可建立
    op.execute(
        """
        UPDATE "user" SET username = LEFT(email, 30) || '_' || LEFT(id::text, 8)
        WHERE id IN (
            SELECT id FROM (
                SELECT id, ROW_NUMBER() OVER (PARTITION BY LEFT(email, 50) ORDER BY id) AS rn
                FROM "user"
            ) dup WHERE rn > 1
        )
        """
    )
    op.alter_column('user', 'username', existing_type=sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False)
    op.create_index(op.f('ix_user_username'), 'user', ['username'], unique=True)


def downgrade():
    op.drop_index(op.f('ix_user_username'), table_name='user')
    op.drop_column('user', 'motto')
    op.drop_column('user', 'mobile')
    op.drop_column('user', 'avatar')
    op.drop_column('user', 'nickname')
    op.drop_column('user', 'username')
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
    sa.Enum(name='menuitemtype').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='permissionorigin').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='rolestatus').drop(op.get_bind(), checkfirst=True)
