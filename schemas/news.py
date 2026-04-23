from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

from schemas.base import NewsItemBase




class NewsListResponse(BaseModel):
    list:list[NewsItemBase]
    total:int
    has_more:bool = Field(...,alias="hasMore")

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
    publish_time: Optional[datetime] = Field(None,alias="publishedTime")
    related_news: list[NewsItemBase] =Field(default_factory=list, alias="relatedNews")


    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class NewsSearchSuggestResponse(BaseModel):
    list:list[NewsItemBase]
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )



