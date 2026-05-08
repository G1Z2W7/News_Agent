from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class NotificationItemResponse(BaseModel):
    id: int
    recipient_user_id: int = Field(..., alias="recipientUserId")
    sender_user_id: int = Field(..., alias="senderUserId")
    type: str
    news_id: int = Field(..., alias="newsId")
    comment_id: Optional[int] = Field(None, alias="commentId")
    target_comment_id: Optional[int] = Field(None, alias="targetCommentId")
    root_comment_id: Optional[int] = Field(None, alias="rootCommentId")
    content: str
    is_read: bool = Field(..., alias="isRead")
    created_at: datetime = Field(..., alias="createdTime")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class NotificationListResponse(BaseModel):
    list: list[NotificationItemResponse]
    total: int
    has_more: bool = Field(..., alias="hasMore")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )


class NotificationUnreadCountResponse(BaseModel):
    unread_count: int = Field(..., alias="unreadCount")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )