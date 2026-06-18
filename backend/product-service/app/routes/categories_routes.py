from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category
from app.schemas import CategoriesResponse, CategoryItem, CategoryNode

router = APIRouter(prefix="/api/v1/categories", tags=["Categories v1"])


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
            children_by_parent.setdefault(child.parent_id, []).append(
                CategoryNode(id=child.id, name=child.name, slug=child.slug)
            )

    items = [
        CategoryItem(
            id=parent.id,
            name=parent.name,
            slug=parent.slug,
            sub_categories=children_by_parent.get(parent.id, []),
        )
        for parent in parents
    ]

    return CategoriesResponse(items=items)
