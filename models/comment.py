from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.news import News
from models.users import User


class Comment(Base):
    __tablename__ = "comment"
    __table_args__ = (
        Index("ix_comment_news_id", "news_id"),
        Index("ix_comment_user_id", "user_id"),
        Index("ix_comment_parent_id", "parent_id"),
        Index("ix_comment_root_id", "root_id"),
        Index("ix_comment_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="评论ID")
    news_id: Mapped[int] = mapped_column(Integer, ForeignKey(News.id), nullable=False, comment="新闻ID")
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey(User.id), nullable=False, comment="用户ID")
    parent_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment="父评论ID")
    root_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment="根评论ID")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="评论内容")
    status: Mapped[str] = mapped_column(String(20), default="normal", nullable=False, comment="评论状态")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, comment="创建时间")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
        nullable=False,
        comment="更新时间",
    )
