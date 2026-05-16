from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class AgentToolCallLog(Base):
    __tablename__ = "agent_tool_call_log"
    __table_args__ = (
        Index("idx_agent_tool_call_log_session_id", "session_id"),
        Index("idx_agent_tool_call_log_user_id", "user_id"),
        Index("idx_agent_tool_call_log_run_id", "run_id"),
        Index("idx_agent_tool_call_log_tool_name", "tool_name"),
        Index("idx_agent_tool_call_log_status", "status"),
        Index("idx_agent_tool_call_log_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="对外会话ID")
    user_id: Mapped[int | None] = mapped_column(MySQLInteger(unsigned=True), nullable=True, comment="当前用户ID")
    run_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="单次Agent运行ID")
    step_no: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), nullable=False, default=1, comment="ReAct步骤号")
    tool_call_id: Mapped[str] = mapped_column(String(100), nullable=False, comment="模型输出的工具调用ID")
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="工具名称")
    tool_arguments_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="工具参数JSON")
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="started",
        comment="started/success/failed/confirmation_required",
    )
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="工具结果JSON")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="工具执行错误信息")
    llm_intent: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="当前模型意图")
    provider: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="模型提供方")
    message_preview: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="用户消息摘要")
    duration_ms: Mapped[int | None] = mapped_column(MySQLInteger(unsigned=True), nullable=True, comment="工具执行耗时ms")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
