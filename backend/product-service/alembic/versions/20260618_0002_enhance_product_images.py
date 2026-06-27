"""Enhance product_images table with traceability and variant tracking

Revision ID: 20260618_0002
Revises: 20260617_0001
Create Date: 2026-06-18 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = '20260618_0002'
down_revision = '20260617_0001'
branch_labels = None
depends_on = None


def _get_existing_columns(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {col["name"] for col in inspector.get_columns(table_name)}


def _get_existing_indexes(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {idx["name"] for idx in inspector.get_indexes(table_name)}

def upgrade():
    """Add columns for image storage, validation, and traceability"""
    product_image_columns = _get_existing_columns("product_images")
    product_columns = _get_existing_columns("products")

    # Add new columns to product_images only if missing.
    product_image_column_defs = [
        ("storage_bucket", sa.Column("storage_bucket", sa.String(255), nullable=False, server_default="ai-shopping-product-media")),
        ("object_path", sa.Column("object_path", sa.Text(), nullable=True)),
        ("has_thumbnail", sa.Column("has_thumbnail", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("has_card_variant", sa.Column("has_card_variant", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("has_large_variant", sa.Column("has_large_variant", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("mime_type", sa.Column("mime_type", sa.String(50), nullable=True)),
        ("width", sa.Column("width", sa.Integer(), nullable=True)),
        ("height", sa.Column("height", sa.Integer(), nullable=True)),
        ("file_size_bytes", sa.Column("file_size_bytes", sa.BigInteger(), nullable=True)),
        ("checksum_sha256", sa.Column("checksum_sha256", sa.String(64), nullable=True)),
        ("source_url", sa.Column("source_url", sa.Text(), nullable=True)),
        ("source_license", sa.Column("source_license", sa.String(100), nullable=True)),
        ("ingestion_batch_id", sa.Column("ingestion_batch_id", sa.String(100), nullable=True)),
        ("uploaded_by", sa.Column("uploaded_by", sa.String(255), nullable=True)),
        ("cdn_cache_ttl", sa.Column("cdn_cache_ttl", sa.Integer(), nullable=False, server_default="86400")),
    ]
    for column_name, column_def in product_image_column_defs:
        if column_name not in product_image_columns:
            op.add_column("product_images", column_def)

    # Create indexes for performance only if missing.
    image_indexes = _get_existing_indexes("product_images")
    if "idx_product_images_batch" not in image_indexes:
        op.create_index("idx_product_images_batch", "product_images", ["ingestion_batch_id"])
    if "idx_product_images_checksum" not in image_indexes:
        op.create_index("idx_product_images_checksum", "product_images", ["checksum_sha256"])
    if "idx_product_images_source" not in image_indexes:
        op.create_index("idx_product_images_source", "product_images", ["source_url"])

    # Add description to products table only if missing.
    if "description" not in product_columns:
        op.add_column("products", sa.Column("description", sa.Text(), nullable=True))
    
    print("✓ Enhanced product_images table with 15 new columns")
    print("✓ Created 3 performance indexes")
    print("✓ Added description column to products table")

def downgrade():
    """Rollback: remove added columns and indexes"""
    image_indexes = _get_existing_indexes("product_images")
    image_columns = _get_existing_columns("product_images")
    product_columns = _get_existing_columns("products")

    # Drop indexes if present.
    if "idx_product_images_source" in image_indexes:
        op.drop_index("idx_product_images_source", table_name="product_images")
    if "idx_product_images_checksum" in image_indexes:
        op.drop_index("idx_product_images_checksum", table_name="product_images")
    if "idx_product_images_batch" in image_indexes:
        op.drop_index("idx_product_images_batch", table_name="product_images")

    # Drop columns from product_images if present.
    for column_name in [
        "cdn_cache_ttl",
        "uploaded_by",
        "ingestion_batch_id",
        "source_license",
        "source_url",
        "checksum_sha256",
        "file_size_bytes",
        "height",
        "width",
        "mime_type",
        "has_large_variant",
        "has_card_variant",
        "has_thumbnail",
        "object_path",
        "storage_bucket",
    ]:
        if column_name in image_columns:
            op.drop_column("product_images", column_name)

    # Drop column from products if present.
    if "description" in product_columns:
        op.drop_column("products", "description")
    
    print("✓ Rolled back all changes")
