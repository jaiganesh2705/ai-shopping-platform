"""Add ai_collections persistence and feedback learning tables

Revision ID: 20260712_0005
Revises: 20260708_0004
Create Date: 2026-07-12 21:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "20260712_0005"
down_revision = "20260708_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_collections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("collection_id", sa.String(length=64), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("seed", sa.String(length=120), nullable=False),
        sa.Column("hero_title", sa.String(length=255), nullable=True),
        sa.Column("hero_image_url", sa.String(length=1024), nullable=True),
        sa.Column("intent", sa.String(length=80), nullable=False, server_default=sa.text("'general_search'")),
        sa.Column("categories_json", sa.Text(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("keywords_json", sa.Text(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("price_hint", sa.String(length=30), nullable=False, server_default=sa.text("'unspecified'")),
        sa.Column("source", sa.String(length=40), nullable=False, server_default=sa.text("'fallback'")),
        sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("section_title", sa.String(length=255), nullable=False, server_default=sa.text("'AI Curated Collection'")),
        sa.Column("section_subtitle", sa.String(length=600), nullable=False, server_default=sa.text("'Personalized for your prompt'")),
        sa.Column("story_intro", sa.Text(), nullable=True),
        sa.Column("badges_json", sa.Text(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("ranking_weights_json", sa.Text(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_ai_collections_collection_id", "ai_collections", ["collection_id"], unique=True)
    op.create_index("ix_ai_collections_seed", "ai_collections", ["seed"])
    op.create_index("ix_ai_collections_created_at", "ai_collections", ["created_at"])

    op.create_table(
        "ai_collection_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("collection_id", sa.Integer(), sa.ForeignKey("ai_collections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rank_position", sa.Integer(), nullable=False),
        sa.Column("ai_score", sa.Numeric(10, 6), nullable=False, server_default=sa.text("0")),
        sa.Column("ai_reason", sa.Text(), nullable=False),
        sa.Column("ai_reason_short", sa.String(length=255), nullable=False),
        sa.Column("ai_signals_json", sa.Text(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("intent_keywords_json", sa.Text(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("ai_copy_snippet", sa.String(length=400), nullable=True),
        sa.Column("snapshot_title", sa.String(length=255), nullable=False),
        sa.Column("snapshot_brand", sa.String(length=120), nullable=True),
        sa.Column("snapshot_currency", sa.String(length=10), nullable=False, server_default=sa.text("'INR'")),
        sa.Column("snapshot_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("snapshot_category_name", sa.String(length=150), nullable=True),
        sa.Column("snapshot_category_slug", sa.String(length=150), nullable=True),
        sa.Column("snapshot_image_url", sa.String(length=1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("collection_id", "rank_position", name="uq_ai_collection_item_rank"),
    )
    op.create_index("ix_ai_collection_items_collection_id", "ai_collection_items", ["collection_id"])
    op.create_index("ix_ai_collection_items_product_id", "ai_collection_items", ["product_id"])

    op.create_table(
        "ai_collection_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("collection_id", sa.Integer(), sa.ForeignKey("ai_collections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("collection_item_id", sa.Integer(), sa.ForeignKey("ai_collection_items.id", ondelete="SET NULL"), nullable=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("session_id", sa.String(length=100), nullable=True),
        sa.Column("signal_weight", sa.Numeric(8, 4), nullable=False, server_default=sa.text("1")),
        sa.Column("context_query", sa.String(length=500), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_ai_collection_events_collection_id", "ai_collection_events", ["collection_id"])
    op.create_index("ix_ai_collection_events_collection_item_id", "ai_collection_events", ["collection_item_id"])
    op.create_index("ix_ai_collection_events_product_id", "ai_collection_events", ["product_id"])
    op.create_index("ix_ai_collection_events_event_type", "ai_collection_events", ["event_type"])
    op.create_index("ix_ai_collection_events_user_id", "ai_collection_events", ["user_id"])
    op.create_index("ix_ai_collection_events_session_id", "ai_collection_events", ["session_id"])
    op.create_index("ix_ai_collection_events_occurred_at", "ai_collection_events", ["occurred_at"])

    op.create_table(
        "ai_ranking_weights",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("profile_name", sa.String(length=50), nullable=False),
        sa.Column("intent_weight", sa.Numeric(8, 4), nullable=False, server_default=sa.text("0.42")),
        sa.Column("lexical_weight", sa.Numeric(8, 4), nullable=False, server_default=sa.text("0.24")),
        sa.Column("embedding_weight", sa.Numeric(8, 4), nullable=False, server_default=sa.text("0.22")),
        sa.Column("price_weight", sa.Numeric(8, 4), nullable=False, server_default=sa.text("0.12")),
        sa.Column("learning_rate", sa.Numeric(8, 4), nullable=False, server_default=sa.text("0.03")),
        sa.Column("click_events", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("add_to_cart_events", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("updated_from_feedback", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("profile_name", name="uq_ai_ranking_weights_profile_name"),
    )


def downgrade() -> None:
    op.drop_table("ai_ranking_weights")

    op.drop_index("ix_ai_collection_events_occurred_at", table_name="ai_collection_events")
    op.drop_index("ix_ai_collection_events_session_id", table_name="ai_collection_events")
    op.drop_index("ix_ai_collection_events_user_id", table_name="ai_collection_events")
    op.drop_index("ix_ai_collection_events_event_type", table_name="ai_collection_events")
    op.drop_index("ix_ai_collection_events_product_id", table_name="ai_collection_events")
    op.drop_index("ix_ai_collection_events_collection_item_id", table_name="ai_collection_events")
    op.drop_index("ix_ai_collection_events_collection_id", table_name="ai_collection_events")
    op.drop_table("ai_collection_events")

    op.drop_index("ix_ai_collection_items_product_id", table_name="ai_collection_items")
    op.drop_index("ix_ai_collection_items_collection_id", table_name="ai_collection_items")
    op.drop_table("ai_collection_items")

    op.drop_index("ix_ai_collections_created_at", table_name="ai_collections")
    op.drop_index("ix_ai_collections_seed", table_name="ai_collections")
    op.drop_index("ix_ai_collections_collection_id", table_name="ai_collections")
    op.drop_table("ai_collections")
