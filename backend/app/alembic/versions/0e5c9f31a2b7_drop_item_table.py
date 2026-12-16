"""Drop item table

Revision ID: 0e5c9f31a2b7
Revises: fe56fa70289e
Create Date: 2026-12-16 00:00:00.000000

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0e5c9f31a2b7"
down_revision = "fe56fa70289e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """上游的演示内容 Items 已被删除，这里移除它留下的表。"""
    op.drop_table("item")


def downgrade() -> None:
    raise NotImplementedError("Items 是已删除的上游演示内容，不支持回滚")
