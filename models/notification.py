from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.comment import Comment
from models.news import News
from models.users import User


class Notification(Base):
    __tablename__ = "notification"
    __table_args__ = (
        Index("idx_notification_recipient_user_id", "recipient_user_id"),
        Index("idx_notification_sender_user_id", "sender_user_id"),
        Index("idx_notification_news_id", "news_id"),
        Index("idx_notification_comment_id", "comment_id"),
        Index("idx_notification_is_read", "is_read"),
        Index("idx_notification_created_at", "created_at"),
        UniqueConstraint(
            "recipient_user_id",
            "type",
            "biz_key",
            name="uq_notification_recipient_type_biz_key",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="通知ID")
    recipient_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(User.id),
        nullable=False,
        comment="接收通知用户ID",
    )
    sender_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(User.id),
        nullable=False,
        comment="发送通知用户ID",
    )
    type: Mapped[str] = mapped_column(String(30), nullable=False, comment="通知类型")
    biz_key: Mapped[str] = mapped_column(String(100), nullable=False, comment="通知业务唯一键")
    news_id: Mapped[int] = mapped_column(Integer, ForeignKey(News.id), nullable=False, comment="新闻ID")
    comment_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey(Comment.id), nullable=True, comment="评论ID")
    target_comment_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment="被回复评论ID")
    root_comment_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment="根评论ID")
    content: Mapped[str] = mapped_column(String(500), nullable=False, comment="通知内容")
    is_read: Mapped[bool] = mapped_column(default=False, nullable=False, comment="是否已读")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, comment="创建时间")
