from datetime import datetime

from sqlalchemy import UniqueConstraint, Index, Integer, ForeignKey, String, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from models.users import User


class BaseModel(DeclarativeBase):
    pass

class SearchHistory(BaseModel):
    __tablename__ = "search_history"

    __table_args__ = (
        UniqueConstraint("user_id", "keyword",
                         name="user_keyword_unique"),
        Index("idx_search_history_user_id", "user_id"),
        Index("idx_search_history_last_search_time",
              "last_search_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True,
                                    autoincrement=True, comment="搜索历史ID")
    user_id: Mapped[int] = mapped_column(Integer,
                                         ForeignKey(User.id), nullable=False, comment="用户ID")
    keyword: Mapped[str] = mapped_column(String(100),
                                         nullable=False, comment="搜索关键词")
    search_count: Mapped[int] = mapped_column(Integer, default=1,
                                              nullable=False, comment="搜索次数")
    last_search_time: Mapped[datetime] = mapped_column(DateTime,
                                                       default=datetime.now, nullable=False, comment="最后搜索时间")
    created_at: Mapped[datetime] = mapped_column(DateTime,
                                                 default=datetime.now, nullable=False, comment="创建时间")
