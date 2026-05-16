from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.agent_task_run import AgentTaskRun


class AgentTaskNode(Base):
    __tablename__ = "agent_task_node"
    __table_args__ = (
        UniqueConstraint("task_run_id", "node_key", name="uk_agent_task_node_key"),
        Index("idx_agent_task_node_task_run_id", "task_run_id"),
        Index("idx_agent_task_node_status", "status"),
        Index("idx_agent_task_node_node_type", "node_type"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    task_run_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(AgentTaskRun.id),
        nullable=False,
        comment="Parent task run id",
    )
    parent_node_id: Mapped[int | None] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey("agent_task_node.id"),
        nullable=True,
        comment="Parent node id",
    )
    superseded_by_node_id: Mapped[int | None] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey("agent_task_node.id"),
        nullable=True,
        comment="Replacement node id after replan",
    )
    node_key: Mapped[str] = mapped_column(String(50), nullable=False, comment="Business node id")
    node_type: Mapped[str] = mapped_column(String(50), nullable=False, comment="Primitive or legacy type")
    strategy: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="Primitive strategy")
    objective: Mapped[str] = mapped_column(Text, nullable=False, comment="Node objective")
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        comment="pending/running/succeeded/failed/blocked/cancelled",
    )
    dispatch_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="queued",
        comment="queued/dispatched/completed/failed",
    )
    dependencies_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Dependency node keys JSON")
    execution_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="serial", comment="serial/parallel")
    assigned_worker: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="Assigned worker label")
    worker_type: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="Worker type")
    worker_run_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="Worker run id")
    expected_output: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="Expected output type")
    artifact_refs_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Artifact refs JSON")
    retry_policy_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Retry policy JSON")
    input_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Input JSON")
    output_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Output JSON")
    observation_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Observation JSON")
    retry_count: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), nullable=False, default=0)
    failure_type: Mapped[str | None] = mapped_column(String(30), nullable=True, comment="retryable/replaceable/degradable/fatal")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Failure message")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
