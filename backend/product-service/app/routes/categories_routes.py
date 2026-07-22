from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.gcs_image_urls import resolve_image_url
from app.models import Category, Product, ProductImage
from app.schemas import CategoriesResponse, CategoryItem, CategoryNode

router = APIRouter(prefix="/api/v1/categories", tags=["Categories v1"])


class CategoryImageSignRequest(BaseModel):
    """Request to sign category image URLs."""
    filenames: list[str]


class CategoryImageSignResponse(BaseModel):
    """Response with signed URLs for category images."""
    signed_urls: dict[str, str | None]


def _get_category_thumbnail_url(db: Session, category_id: int) -> str | None:
    """Get first product primary image URL for a category (no schema change required)."""
    image_row = (
        db.query(ProductImage)
        .join(Product, ProductImage.product_id == Product.id)
        .filter(
            Product.category_id == category_id,
            Product.is_active.is_(True),
            ProductImage.is_primary.is_(True),
        )
        .order_by(ProductImage.display_order.asc(), ProductImage.id.asc())
        .first()
    )
    if not image_row:
        return None
    return resolve_image_url(image_row.image_url)


@router.get("", response_model=CategoriesResponse)
def list_categories(db: Session = Depends(get_db)):
    parents = (
        db.query(Category)
        .filter(Category.parent_id.is_(None), Category.is_active.is_(True))
        .order_by(Category.sort_order.asc(), Category.name.asc())
        .all()
    )

    parent_ids = [parent.id for parent in parents]

    children_by_parent: dict[int, list[CategoryNode]] = {pid: [] for pid in parent_ids}
    if parent_ids:
        children = (
            db.query(Category)
            .filter(Category.parent_id.in_(parent_ids), Category.is_active.is_(True))
            .order_by(Category.parent_id.asc(), Category.sort_order.asc(), Category.name.asc())
            .all()
        )

        for child in children:
            thumbnail_url = _get_category_thumbnail_url(db, child.id)
            children_by_parent.setdefault(child.parent_id, []).append(
                CategoryNode(id=child.id, name=child.name, slug=child.slug, thumbnail_url=thumbnail_url)
            )

    items = []
    for parent in parents:
        parent_thumb = _get_category_thumbnail_url(db, parent.id)
        parent_children = children_by_parent.get(parent.id, [])
        
        # Include all parents with their children, even if no thumbnails yet
        items.append(
            CategoryItem(
                id=parent.id,
                name=parent.name,
                slug=parent.slug,
                thumbnail_url=parent_thumb,
                sub_categories=parent_children,
            )
        )

    return CategoriesResponse(items=items)


@router.post("/images/signed-urls", response_model=CategoryImageSignResponse)
def sign_category_images(request: CategoryImageSignRequest):
    """Generate signed GCS URLs for category images.
    
    Takes a list of image filenames (e.g., ['care-clean.png', 'dream-space.png'])
    and returns signed URLs for secure access from the frontend.
    
    Example:
        POST /api/v1/categories/images/signed-urls
        {"filenames": ["care-clean.png", "dream-space.png"]}
        
    Returns:
        {
            "signed_urls": {
                "care-clean.png": "https://storage.googleapis.com/...?X-Goog-Signature=...",
                "dream-space.png": "https://storage.googleapis.com/...?X-Goog-Signature=..."
            }
        }
    """
    signed_urls = {}
    for filename in request.filenames:
        # Construct the GCS path for category images
        gcs_path = f"CategoryImages/{filename}"
        # Use resolve_image_url to generate signed URL
        signed_url = resolve_image_url(gcs_path)
        signed_urls[filename] = signed_url
    
    return CategoryImageSignResponse(signed_urls=signed_urls)
