from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.agent_session import AgentSession
from models.base import Base
from models.users import User


class AgentPendingAction(Base):
    __tablename__ = "agent_pending_action"
    __table_args__ = (
        Index("idx_agent_pending_action_user_id", "user_id"),
        Index("idx_agent_pending_action_session_id", "agent_session_id"),
        Index("idx_agent_pending_action_status", "status"),
        Index("idx_agent_pending_action_public_action_id", "action_id"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    action_id: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, comment="对外暴露的动作ID")
    user_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(User.id),
        nullable=False,
        comment="动作所属用户ID",
    )
    agent_session_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(AgentSession.id),
        nullable=False,
        comment="关联会话主键ID",
    )
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="目标工具名")
    arguments_json: Mapped[str] = mapped_column(Text, nullable=False, comment="工具参数JSON")
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        comment="pending/executed/cancelled/expired",
    )
    confirmation_message: Mapped[str] = mapped_column(Text, nullable=False, default="", comment="确认提示文案")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    executing_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    failed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="执行失败错误信息")
    execution_result_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="执行结果JSON快照")
