from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import INTEGER as MySQLInteger
from sqlalchemy.orm import Mapped, mapped_column

from models.agent_session import AgentSession
from models.base import Base
from models.users import User


class AgentDraft(Base):
    __tablename__ = "agent_draft"
    __table_args__ = (
        UniqueConstraint("draft_id", name="uk_agent_draft_draft_id"),
        UniqueConstraint("agent_session_id", name="uk_agent_draft_agent_session_id"),
        Index("idx_agent_draft_user_id", "user_id"),
        Index("idx_agent_draft_session_id", "agent_session_id"),
        Index("idx_agent_draft_status", "status"),
    )

    id: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), primary_key=True, autoincrement=True)
    draft_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="Public draft id")
    user_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(User.id),
        nullable=False,
        comment="Owner user id",
    )
    agent_session_id: Mapped[int] = mapped_column(
        MySQLInteger(unsigned=True),
        ForeignKey(AgentSession.id),
        nullable=False,
        comment="Bound agent session id",
    )
    title: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="Draft title")
    description: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="Draft description")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Draft content")
    image: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="Draft cover image url")
    category_id: Mapped[int | None] = mapped_column(MySQLInteger(unsigned=True), nullable=True, comment="Draft category id")
    source_news_id: Mapped[int | None] = mapped_column(
        MySQLInteger(unsigned=True),
        nullable=True,
        comment="Source published news id when editing existing content",
    )
    source_news_title: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Source published news title when editing existing content",
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="drafting", comment="drafting/pending_publish/published/discarded")
    version: Mapped[int] = mapped_column(MySQLInteger(unsigned=True), nullable=False, default=1, comment="Draft version")
    source_mode: Mapped[str | None] = mapped_column(String(30), nullable=True, comment="user_material/rewrite_existing/template_only")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
        nullable=False,
    )
