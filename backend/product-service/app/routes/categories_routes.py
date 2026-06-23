from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.gcs_image_urls import resolve_image_url
from app.models import Category, Product, ProductImage
from app.schemas import CategoriesResponse, CategoryItem, CategoryNode

router = APIRouter(prefix="/api/v1/categories", tags=["Categories v1"])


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
        
        # Include parent if it has thumbnail OR has children with thumbnails
        has_content = parent_thumb is not None or any(child.thumbnail_url for child in parent_children)
        
        if has_content:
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
