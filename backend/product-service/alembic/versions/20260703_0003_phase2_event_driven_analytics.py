"""Phase 2 event-driven analytics tables

Revision ID: 20260703_0003
Revises: 20260618_0002
Create Date: 2026-07-03 10:30:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "20260703_0003"
down_revision = "20260618_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_recent_searches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("session_id", sa.String(length=100), nullable=True),
        sa.Column("query_text", sa.String(length=500), nullable=False),
        sa.Column("intent", sa.String(length=50), nullable=True),
        sa.Column("search_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("last_result_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("last_searched_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_user_recent_searches_user_id", "user_recent_searches", ["user_id"])
    op.create_index("ix_user_recent_searches_session_id", "user_recent_searches", ["session_id"])
    op.create_index("ix_user_recent_searches_query_text", "user_recent_searches", ["query_text"])
    op.create_index("ix_user_recent_searches_last_searched_at", "user_recent_searches", ["last_searched_at"])

    op.create_table(
        "user_recent_clicks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("session_id", sa.String(length=100), nullable=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("click_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("last_clicked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_user_recent_clicks_user_id", "user_recent_clicks", ["user_id"])
    op.create_index("ix_user_recent_clicks_session_id", "user_recent_clicks", ["session_id"])
    op.create_index("ix_user_recent_clicks_product_id", "user_recent_clicks", ["product_id"])
    op.create_index("ix_user_recent_clicks_last_clicked_at", "user_recent_clicks", ["last_clicked_at"])

    op.create_table(
        "product_cooccurrence",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("product_a_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_b_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cooccurrence_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("score", sa.Numeric(8, 4), nullable=False, server_default=sa.text("0")),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("product_a_id < product_b_id", name="ck_product_cooccurrence_order"),
        sa.UniqueConstraint("product_a_id", "product_b_id", name="uq_product_cooccurrence_pair"),
    )
    op.create_index("ix_product_cooccurrence_product_a_id", "product_cooccurrence", ["product_a_id"])
    op.create_index("ix_product_cooccurrence_product_b_id", "product_cooccurrence", ["product_b_id"])
    op.create_index("ix_product_cooccurrence_last_updated_at", "product_cooccurrence", ["last_updated_at"])


def downgrade() -> None:
    op.drop_index("ix_product_cooccurrence_last_updated_at", table_name="product_cooccurrence")
    op.drop_index("ix_product_cooccurrence_product_b_id", table_name="product_cooccurrence")
    op.drop_index("ix_product_cooccurrence_product_a_id", table_name="product_cooccurrence")
    op.drop_table("product_cooccurrence")

    op.drop_index("ix_user_recent_clicks_last_clicked_at", table_name="user_recent_clicks")
    op.drop_index("ix_user_recent_clicks_product_id", table_name="user_recent_clicks")
    op.drop_index("ix_user_recent_clicks_session_id", table_name="user_recent_clicks")
    op.drop_index("ix_user_recent_clicks_user_id", table_name="user_recent_clicks")
    op.drop_table("user_recent_clicks")

    op.drop_index("ix_user_recent_searches_last_searched_at", table_name="user_recent_searches")
    op.drop_index("ix_user_recent_searches_query_text", table_name="user_recent_searches")
    op.drop_index("ix_user_recent_searches_session_id", table_name="user_recent_searches")
    op.drop_index("ix_user_recent_searches_user_id", table_name="user_recent_searches")
    op.drop_table("user_recent_searches")
