from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.agent_task_node import AgentTaskNode
from models.agent_task_run import AgentTaskRun


class AgentWorkerRunLog(Base):
    __tablename__ = "agent_worker_run_log"
    __table_args__ = (
        Index("idx_agent_worker_run_log_task_run_id", "task_run_id"),
        Index("idx_agent_worker_run_log_task_node_id", "task_node_id"),
        Index("idx_agent_worker_run_log_worker_type", "worker_type"),
        Index("idx_agent_worker_run_log_status", "status"),
        Index("idx_agent_worker_run_log_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    worker_run_id: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, comment="Worker run id")
    task_run_id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), ForeignKey(AgentTaskRun.id), nullable=False)
    task_node_id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), ForeignKey(AgentTaskNode.id), nullable=False)
    worker_type: Mapped[str] = mapped_column(String(50), nullable=False, comment="Worker type")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="running", comment="running/succeeded/failed")
    input_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Worker input JSON")
    output_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Worker output JSON")
    observation_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Observation JSON")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Failure message")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
