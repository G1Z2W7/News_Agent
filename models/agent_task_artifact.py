from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from models.agent_task_node import AgentTaskNode
from models.agent_task_run import AgentTaskRun


class AgentTaskArtifact(Base):
    __tablename__ = "agent_task_artifact"
    __table_args__ = (
        Index("idx_agent_task_artifact_task_run_id", "task_run_id"),
        Index("idx_agent_task_artifact_node_id", "node_id"),
        Index("idx_agent_task_artifact_type", "artifact_type"),
        Index("idx_agent_task_artifact_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    task_run_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(AgentTaskRun.id),
        nullable=False,
        comment="所属复杂任务运行主键",
    )
    node_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(AgentTaskNode.id),
        nullable=False,
        comment="所属任务节点主键",
    )
    artifact_key: Mapped[str] = mapped_column(String(80), nullable=False, comment="artifact业务key")
    artifact_type: Mapped[str] = mapped_column(String(50), nullable=False, comment="artifact类型")
    title: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="artifact标题")
    content_json: Mapped[str] = mapped_column(Text, nullable=False, comment="artifact内容JSON")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="artifact摘要")
    version: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
