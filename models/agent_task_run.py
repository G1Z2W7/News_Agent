from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class AgentTaskRun(Base):
    __tablename__ = "agent_task_run"
    __table_args__ = (
        Index("idx_agent_task_run_session_id", "session_id"),
        Index("idx_agent_task_run_user_id", "user_id"),
        Index("idx_agent_task_run_run_id", "run_id"),
        Index("idx_agent_task_run_status", "status"),
        Index("idx_agent_task_run_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, comment="Complex task run id")
    session_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="Public session id")
    user_id: Mapped[int | None] = mapped_column(MySQLInteger(unsigned=True), nullable=True, comment="Current user id")
    run_type: Mapped[str] = mapped_column(String(50), nullable=False, default="complex_task", comment="Run type")
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="planning",
        comment="planning/running/succeeded/partially_succeeded/failed/cancelled",
    )
    user_goal: Mapped[str] = mapped_column(Text, nullable=False, comment="Original user goal")
    normalized_goal_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Normalized goal JSON")
    planner_input_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Planner input JSON")
    planner_output_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Planner output JSON")
    final_result_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Final result JSON")
    last_observation_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Last observation JSON")
    supervisor_state_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Supervisor state JSON")
    degraded_reason: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Degraded delivery reason")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Failure message")
    replan_count: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), nullable=False, default=0)
    active_worker_count: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
