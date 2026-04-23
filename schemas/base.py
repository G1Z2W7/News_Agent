from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class NewsItemBase(BaseModel):
    id:int
    title:str
    description:Optional[str]=None
    image:Optional[str]=None
    author:Optional[str]=None
    category_id:int = Field(..., alias="categoryId")
    views:int
    publish_time:Optional[datetime]=Field(None, alias="publishedTime")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class CommentItem(BaseModel):
    id: int
    news_id: int = Field(..., alias="newsId")
    user_id: int = Field(..., alias="userId")
    parent_id: Optional[int] = Field(None, alias="parentId")
    root_id: Optional[int] = Field(None, alias="rootId")
    content: str
    status: str
    created_at: datetime = Field(..., alias="createdTime")
