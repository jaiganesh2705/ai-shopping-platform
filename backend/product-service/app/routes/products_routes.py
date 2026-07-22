import os

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.gcs_image_urls import resolve_image_url
from app.models import Category, Product, ProductImage, RelatedProduct, ProductReview
from app.schemas import (
    ProductDetailResponse,
    ProductImageBatchItem,
    ProductImageBatchRequest,
    ProductImageBatchResponse,
    ProductImageResponse,
    ProductListItem,
    ProductListResponse,
    ProductReviewItem,
    ProductReviewResponse,
    SimilarProductItem,
)

router = APIRouter(prefix="/api/v1/products", tags=["Products v1"])

DEFAULT_CAROUSEL_FILES = [
    "Designer_1.png",
    "Designer_2.png",
    "Designer_3.png",
    "3d-rendering-for-interior-design-modern-1536x1536.webp",
    "3d-rendering-for-interior-design-luxury-1536x1536.webp",
]

DEFAULT_LANDING_BANNER_FILES = [
    "Home Page 1.png",
    "Home page 2.png",
    "Home page 3.png",
    "Home page 4.png",
    "Home page 5.png",
    "Home page 6.png",
    "Home page 7.png",
    "Home Page 8.png",
    "Home Page 9.png",
    "Home Page 10.png",
    "Home Page 11.png",
    "Home Page 12.png",
]


def _build_category_filter_ids(db: Session, category_slug: str) -> list[int]:
    selected = (
        db.query(Category)
        .filter(Category.slug == category_slug, Category.is_active.is_(True))
        .first()
    )
    if not selected:
        return []

    category_ids = [selected.id]
    children = (
        db.query(Category.id)
        .filter(Category.parent_id == selected.id, Category.is_active.is_(True))
        .all()
    )
    category_ids.extend([row.id for row in children])
    return category_ids


def _get_primary_images_by_product(db: Session, product_ids: list[int]) -> dict[int, str]:
    if not product_ids:
        return {}

    primary_images = (
        db.query(ProductImage)
        .filter(ProductImage.product_id.in_(product_ids), ProductImage.is_primary.is_(True))
        .order_by(ProductImage.product_id.asc(), ProductImage.display_order.asc(), ProductImage.id.asc())
        .all()
    )

    image_map: dict[int, str] = {}
    for image in primary_images:
        if image.product_id not in image_map:
            image_map[image.product_id] = resolve_image_url(image.image_url)

    missing = [pid for pid in product_ids if pid not in image_map]
    if missing:
        fallback_images = (
            db.query(ProductImage)
            .filter(ProductImage.product_id.in_(missing))
            .order_by(ProductImage.product_id.asc(), ProductImage.display_order.asc(), ProductImage.id.asc())
            .all()
        )
        for image in fallback_images:
            if image.product_id not in image_map:
                image_map[image.product_id] = resolve_image_url(image.image_url)

    return image_map


@router.get("/carousel")
def get_carousel_images():
    bucket = os.getenv("CAROUSEL_BUCKET", "cs-pcs-gcp-cr-10055-ecommerce-poc-assets").strip()
    prefix = os.getenv("CAROUSEL_PREFIX", "carousel images").strip().strip("/")
    file_names_raw = os.getenv("CAROUSEL_FILES", "")

    file_names = [name.strip() for name in file_names_raw.split(",") if name.strip()]
    if not file_names:
        file_names = DEFAULT_CAROUSEL_FILES

    items = []
    for file_name in file_names:
        object_path = f"{prefix}/{file_name}" if prefix else file_name
        image_url = resolve_image_url(f"gs://{bucket}/{object_path}")
        items.append({
            "file_name": file_name,
            "image_url": image_url,
        })

    return {
        "version": "v1",
        "items": items,
    }


@router.get("/landing-banners")
def get_landing_banner_images():
    bucket = os.getenv("LANDING_BANNER_BUCKET", "cs-pcs-gcp-cr-10055-ecommerce-poc-assets").strip()
    prefix = os.getenv("LANDING_BANNER_PREFIX", "Banners-Landing page").strip().strip("/")
    file_names_raw = os.getenv("LANDING_BANNER_FILES", "")

    file_names = [name.strip() for name in file_names_raw.split(",") if name.strip()]
    if not file_names:
        file_names = DEFAULT_LANDING_BANNER_FILES

    items = []
    for file_name in file_names:
        object_path = f"{prefix}/{file_name}" if prefix else file_name
        image_url = resolve_image_url(f"gs://{bucket}/{object_path}")
        items.append({
            "file_name": file_name,
            "image_url": image_url,
        })

    return {
        "version": "v1",
        "items": items,
    }


@router.post("/images/batch", response_model=ProductImageBatchResponse)
def refresh_product_images(
    payload: ProductImageBatchRequest,
    db: Session = Depends(get_db),
):
    """Return fresh (freshly-signed) primary image URLs for a batch of products.

    Used by the cart to re-hydrate image URLs on every read, because the
    URLs stored on cart lines are signed GCS URLs that expire after 30
    minutes. Rebuilding them per cart response is what keeps cart
    thumbnails from turning into broken "No Image" placeholders after
    the signed URL TTL elapses.
    """
    unique_ids = list({pid for pid in payload.product_ids if isinstance(pid, int) and pid > 0})
    if not unique_ids:
        return ProductImageBatchResponse(items=[])
    image_map = _get_primary_images_by_product(db, unique_ids)
    return ProductImageBatchResponse(
        items=[
            ProductImageBatchItem(product_id=pid, image_url=image_map.get(pid))
            for pid in unique_ids
        ]
    )


@router.get("", response_model=ProductListResponse)
def list_products(
    category_slug: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    base_query = db.query(Product).filter(Product.is_active.is_(True))

    if category_slug:
        category_ids = _build_category_filter_ids(db, category_slug)
        if not category_ids:
            return ProductListResponse(
                items=[],
                total_count=0,
                limit=limit,
                offset=offset,
                has_next=False,
                selected_category_slug=category_slug,
            )
        base_query = base_query.filter(Product.category_id.in_(category_ids))

    total_count = base_query.with_entities(func.count(Product.id)).scalar() or 0
    products = (
        base_query.order_by(Product.is_featured.desc(), Product.updated_at.desc(), Product.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    product_ids = [product.id for product in products]
    image_map = _get_primary_images_by_product(db, product_ids)

    items = [
        ProductListItem(
            id=product.id,
            sku=product.sku,
            title=product.title,
            short_description=product.short_description,
            brand=product.brand,
            currency=product.currency,
            price=float(product.price),
            compare_at_price=float(product.compare_at_price) if product.compare_at_price is not None else None,
            rating_avg=float(product.rating_avg),
            rating_count=product.rating_count,
            stock_qty=product.stock_qty,
            is_featured=product.is_featured,
            category_name=product.category.name if product.category else None,
            category_slug=product.category.slug if product.category else None,
            primary_image_url=image_map.get(product.id),
        )
        for product in products
    ]

    return ProductListResponse(
        items=items,
        total_count=total_count,
        limit=limit,
        offset=offset,
        has_next=(offset + limit) < total_count,
        selected_category_slug=category_slug,
    )


@router.get("/{product_id}", response_model=ProductDetailResponse)
def get_product_detail(product_id: int, db: Session = Depends(get_db)):
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.is_active.is_(True))
        .first()
    )

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    images = (
        db.query(ProductImage)
        .filter(ProductImage.product_id == product.id)
        .order_by(ProductImage.is_primary.desc(), ProductImage.display_order.asc(), ProductImage.id.asc())
        .all()
    )
    image_items = [
        ProductImageResponse(
            id=image.id,
            image_url=resolve_image_url(image.image_url),
            alt_text=image.alt_text,
            is_primary=image.is_primary,
        )
        for image in images
    ]

    related_rows = (
        db.query(RelatedProduct, Product)
        .join(Product, Product.id == RelatedProduct.related_product_id)
        .filter(
            RelatedProduct.product_id == product.id,
            Product.is_active.is_(True),
            RelatedProduct.relation_type == "similar",
        )
        .order_by(RelatedProduct.score.desc(), Product.id.desc())
        .limit(8)
        .all()
    )

    similar_products: list[SimilarProductItem] = []
    if related_rows:
        related_product_ids = [related_product.id for _, related_product in related_rows]
        related_image_map = _get_primary_images_by_product(db, related_product_ids)
        for related, related_product in related_rows:
            similar_products.append(
                SimilarProductItem(
                    id=related_product.id,
                    sku=related_product.sku,
                    title=related_product.title,
                    currency=related_product.currency,
                    price=float(related_product.price),
                    category_slug=related_product.category.slug if related_product.category else None,
                    image_url=related_image_map.get(related_product.id),
                    relation_type=related.relation_type,
                )
            )
    elif product.category_id is not None:
        fallback_rows = (
            db.query(Product)
            .filter(
                Product.is_active.is_(True),
                Product.category_id == product.category_id,
                Product.id != product.id,
            )
            .order_by(Product.is_featured.desc(), Product.updated_at.desc(), Product.id.desc())
            .limit(8)
            .all()
        )
        fallback_ids = [row.id for row in fallback_rows]
        fallback_image_map = _get_primary_images_by_product(db, fallback_ids)
        for row in fallback_rows:
            similar_products.append(
                SimilarProductItem(
                    id=row.id,
                    sku=row.sku,
                    title=row.title,
                    currency=row.currency,
                    price=float(row.price),
                    category_slug=row.category.slug if row.category else None,
                    image_url=fallback_image_map.get(row.id),
                    relation_type="similar",
                )
            )

    return ProductDetailResponse(
        id=product.id,
        sku=product.sku,
        title=product.title,
        short_description=product.short_description,
        description=product.description,
        brand=product.brand,
        currency=product.currency,
        price=float(product.price),
        compare_at_price=float(product.compare_at_price) if product.compare_at_price is not None else None,
        stock_qty=product.stock_qty,
        is_active=product.is_active,
        is_featured=product.is_featured,
        rating_avg=float(product.rating_avg),
        rating_count=product.rating_count,
        category_id=product.category_id,
        category_name=product.category.name if product.category else None,
        category_slug=product.category.slug if product.category else None,
        images=image_items,
        similar_products=similar_products,
    )


@router.get("/{product_id}/reviews", response_model=ProductReviewResponse)
def get_product_reviews(
    product_id: int,
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Fetch customer reviews for a product, sorted by helpful count and recency."""
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.is_active.is_(True))
        .first()
    )

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    reviews = (
        db.query(ProductReview)
        .filter(
            ProductReview.product_id == product_id,
            ProductReview.is_approved.is_(True),
        )
        .order_by(ProductReview.helpful_count.desc(), ProductReview.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    total_count = (
        db.query(func.count(ProductReview.id))
        .filter(
            ProductReview.product_id == product_id,
            ProductReview.is_approved.is_(True),
        )
        .scalar()
    )

    # Calculate average rating from all reviews (including non-displayed)
    avg_rating = (
        db.query(func.avg(ProductReview.rating))
        .filter(
            ProductReview.product_id == product_id,
            ProductReview.is_approved.is_(True),
        )
        .scalar()
    )

    review_items = [
        ProductReviewItem(
            id=review.id,
            rating=review.rating,
            title=review.title,
            review_text=review.review_text,
            is_verified_purchase=review.is_verified_purchase,
            helpful_count=review.helpful_count,
            created_at=review.created_at,
            user_id=review.user_id,
        )
        for review in reviews
    ]

    return ProductReviewResponse(
        product_id=product_id,
        reviews=review_items,
        total_count=total_count,
        average_rating=float(avg_rating) if avg_rating else 0.0,
    )