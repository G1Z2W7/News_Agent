from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

from schemas.base import NewsItemBase


class NewsCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=500)
    content: str = Field(..., min_length=1)
    image: Optional[str] = Field(None, max_length=255)
    category_id: int = Field(..., alias="categoryId")

    model_config = ConfigDict(
        populate_by_name=True
    )


class NewsUpdateRequest(NewsCreateRequest):
    pass


class NewsListResponse(BaseModel):
    list: list[NewsItemBase]
    total: int
    has_more: bool = Field(..., alias="hasMore")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class NewsDetailResponse(BaseModel):
    id: int
    title: str
    content: str
    description: Optional[str] = None
    image: Optional[str] = None
    author: Optional[str] = None
    category_id: int = Field(..., alias="categoryId")
    views: int
    publish_time: Optional[datetime] = Field(None, alias="publishedTime")
    related_news: list[NewsItemBase] = Field(default_factory=list, alias="relatedNews")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class UserNewsDetailResponse(BaseModel):
    id: int
    title: str
    content: str
    description: Optional[str] = None
    image: Optional[str] = None
    author: Optional[str] = None
    category_id: int = Field(..., alias="categoryId")
    views: int
    publish_time: Optional[datetime] = Field(None, alias="publishedTime")
    created_at: Optional[datetime] = Field(None, alias="createdTime")
    updated_at: Optional[datetime] = Field(None, alias="updatedTime")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class NewsSearchSuggestResponse(BaseModel):
    list: list[NewsItemBase]

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )