-- Migration: Enhance product_images for real-world ecommerce
-- File: backend/product-service/alembic/versions/20260618_0002_enhance_product_images.py
-- Status: Ready to run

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

def upgrade():
    """Add columns for image storage, validation, and traceability"""
    
    # Add new columns to product_images
    op.add_column('product_images',
        sa.Column('storage_bucket', sa.String(255), nullable=False, server_default='ai-shopping-product-media'))
    op.add_column('product_images',
        sa.Column('object_path', sa.Text(), nullable=True))
    op.add_column('product_images',
        sa.Column('has_thumbnail', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('product_images',
        sa.Column('has_card_variant', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('product_images',
        sa.Column('has_large_variant', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('product_images',
        sa.Column('mime_type', sa.String(50), nullable=True))
    op.add_column('product_images',
        sa.Column('width', sa.Integer(), nullable=True))
    op.add_column('product_images',
        sa.Column('height', sa.Integer(), nullable=True))
    op.add_column('product_images',
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=True))
    op.add_column('product_images',
        sa.Column('checksum_sha256', sa.String(64), nullable=True))
    op.add_column('product_images',
        sa.Column('source_url', sa.Text(), nullable=True))
    op.add_column('product_images',
        sa.Column('source_license', sa.String(100), nullable=True))
    op.add_column('product_images',
        sa.Column('ingestion_batch_id', sa.String(100), nullable=True))
    op.add_column('product_images',
        sa.Column('uploaded_by', sa.String(255), nullable=True))
    op.add_column('product_images',
        sa.Column('cdn_cache_ttl', sa.Integer(), nullable=False, server_default='86400'))
    
    # Create indexes for performance
    op.create_index('idx_product_images_batch', 'product_images', ['ingestion_batch_id'])
    op.create_index('idx_product_images_checksum', 'product_images', ['checksum_sha256'])
    op.create_index('idx_product_images_source', 'product_images', ['source_url'])
    
    # Add description to products table
    op.add_column('products',
        sa.Column('description', sa.Text(), nullable=True))
    
    print("✓ Enhanced product_images table with 15 new columns")
    print("✓ Created 3 performance indexes")
    print("✓ Added description column to products table")

def downgrade():
    """Rollback: remove added columns and indexes"""
    
    # Drop indexes
    op.drop_index('idx_product_images_source', table_name='product_images')
    op.drop_index('idx_product_images_checksum', table_name='product_images')
    op.drop_index('idx_product_images_batch', table_name='product_images')
    
    # Drop columns from product_images
    op.drop_column('product_images', 'cdn_cache_ttl')
    op.drop_column('product_images', 'uploaded_by')
    op.drop_column('product_images', 'ingestion_batch_id')
    op.drop_column('product_images', 'source_license')
    op.drop_column('product_images', 'source_url')
    op.drop_column('product_images', 'checksum_sha256')
    op.drop_column('product_images', 'file_size_bytes')
    op.drop_column('product_images', 'height')
    op.drop_column('product_images', 'width')
    op.drop_column('product_images', 'mime_type')
    op.drop_column('product_images', 'has_large_variant')
    op.drop_column('product_images', 'has_card_variant')
    op.drop_column('product_images', 'has_thumbnail')
    op.drop_column('product_images', 'object_path')
    op.drop_column('product_images', 'storage_bucket')
    
    # Drop column from products
    op.drop_column('products', 'description')
    
    print("✓ Rolled back all changes")
