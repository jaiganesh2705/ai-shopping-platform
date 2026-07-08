"""Add cart_signals table for recommendation inputs

Revision ID: 20260708_0004
Revises: 20260703_0003
Create Date: 2026-07-08 12:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "20260708_0004"
down_revision = "20260703_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cart_signals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("session_id", sa.String(length=100), nullable=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("cart_subtotal", sa.Numeric(12, 2), nullable=True),
        sa.Column("signal_strength", sa.Numeric(8, 4), nullable=False, server_default=sa.text("1")),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_cart_signals_user_id", "cart_signals", ["user_id"])
    op.create_index("ix_cart_signals_session_id", "cart_signals", ["session_id"])
    op.create_index("ix_cart_signals_product_id", "cart_signals", ["product_id"])
    op.create_index("ix_cart_signals_event_type", "cart_signals", ["event_type"])
    op.create_index("ix_cart_signals_occurred_at", "cart_signals", ["occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_cart_signals_occurred_at", table_name="cart_signals")
    op.drop_index("ix_cart_signals_event_type", table_name="cart_signals")
    op.drop_index("ix_cart_signals_product_id", table_name="cart_signals")
    op.drop_index("ix_cart_signals_session_id", table_name="cart_signals")
    op.drop_index("ix_cart_signals_user_id", table_name="cart_signals")
    op.drop_table("cart_signals")
