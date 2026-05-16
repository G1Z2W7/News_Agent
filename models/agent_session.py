from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.users import User


class AgentSession(Base):
    __tablename__ = "agent_session"
    __table_args__ = (
        UniqueConstraint("session_id", name="uk_agent_session_session_id"),
        Index("idx_agent_session_user_id", "user_id"),
        Index("idx_agent_session_session_id", "session_id"),
        Index("idx_agent_session_updated_at", "updated_at"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="对外暴露的会话ID")
    user_id: Mapped[int | None] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(User.id),
        nullable=True,
        comment="会话所属用户ID，匿名会话可为空",
    )
    title: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="新会话",
        comment="会话标题",
    )
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="当前会话摘要")
    summarized_message_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="已摘要的消息总数"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
        nullable=False,
    )


class AgentMessage(Base):
    __tablename__ = "agent_message"
    __table_args__ = (
        UniqueConstraint("agent_session_id", "message_order", name="uk_agent_message_order"),
        Index("idx_agent_message_agent_session_id", "agent_session_id"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    agent_session_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(AgentSession.id),
        nullable=False,
        comment="关联的AgentSession主键",
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False, comment="消息角色")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="消息内容")
    message_order: Mapped[int] = mapped_column(Integer, nullable=False, comment="消息顺序")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
