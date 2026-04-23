from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

from schemas.base import CommentItem


class CommentAddRequest(BaseModel):
    news_id: int = Field(..., alias='newsId')
    parent_id: int = Field(None, alias='parentId')
    content: str = Field(...,min_length=1,max_length=500)


class CommentItemResponse(CommentItem):
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    reply_count: int = Field(0, alias="replyCount")
    replies:list["CommentItemResponse"]=Field(default_factory=list, alias="replies")


    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )
CommentItemResponse.model_rebuild()

class CommentListResponse(BaseModel):
    list:list[CommentItemResponse]
    total: int
    has_more: bool=Field(..., alias='hasMore')
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )



