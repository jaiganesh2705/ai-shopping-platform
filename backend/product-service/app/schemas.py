from pydantic import BaseModel


class CategoryNode(BaseModel):
    id: int
    name: str
    slug: str


class CategoryItem(BaseModel):
    id: int
    name: str
    slug: str
    sub_categories: list[CategoryNode]


class CategoriesResponse(BaseModel):
    version: str = "v1"
    items: list[CategoryItem]
