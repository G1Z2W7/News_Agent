from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.agent_task_node import AgentTaskNode
from models.agent_task_run import AgentTaskRun


class AgentTaskReplanLog(Base):
    __tablename__ = "agent_task_replan_log"
    __table_args__ = (
        Index("idx_agent_task_replan_log_task_run_id", "task_run_id"),
        Index("idx_agent_task_replan_log_trigger_node_id", "trigger_node_id"),
        Index("idx_agent_task_replan_log_status", "status"),
        Index("idx_agent_task_replan_log_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    task_run_id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), ForeignKey(AgentTaskRun.id), nullable=False)
    trigger_node_id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), ForeignKey(AgentTaskNode.id), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="started", comment="started/applied/rejected/failed")
    observation_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Observation JSON")
    planner_input_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Replan input JSON")
    planner_output_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Replan output JSON")
    applied_patch_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Applied patch JSON")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Failure message")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
