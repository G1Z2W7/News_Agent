from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from agent.schemas.action import PendingActionPayload
from agent.schemas.draft import AgentDraftPayload


class AgentToolCallDebug(BaseModel):
    tool_name: str = Field(..., alias="toolName")
    success: bool
    error: Optional[str] = None

    model_config = ConfigDict(populate_by_name=True)


class AgentChatAttachment(BaseModel):
    attachment_id: Optional[str] = Field(default=None, alias="attachmentId")
    type: str
    name: str
    mime_type: Optional[str] = Field(default=None, alias="mimeType")
    url: Optional[str] = None
    path: Optional[str] = None
    purpose: str = "source_material"

    model_config = ConfigDict(populate_by_name=True)


class AgentChatRequest(BaseModel):
    session_id: Optional[str] = Field(default=None, alias="sessionId")
    message: str = Field(..., min_length=1, max_length=4000)
    attachments: list[AgentChatAttachment] = Field(default_factory=list)

    model_config = ConfigDict(populate_by_name=True)


class AgentChatDebug(BaseModel):
    provider: str
    intent: str
    tool_calls: list[AgentToolCallDebug] = Field(default_factory=list, alias="toolCalls")
    steps: int = 0
    session_summary_used: bool = Field(False, alias="sessionSummaryUsed")
    user_profile_used: bool = Field(False, alias="userProfileUsed")

    model_config = ConfigDict(populate_by_name=True)


class AgentChatResponse(BaseModel):
    session_id: str = Field(..., alias="sessionId")
    reply: str
    history_count: int = Field(..., alias="historyCount")
    requires_confirmation: bool = Field(False, alias="requiresConfirmation")
    pending_action: PendingActionPayload | None = Field(default=None, alias="pendingAction")
    draft: AgentDraftPayload | None = None
    draft_updated: bool = Field(False, alias="draftUpdated")
    debug: AgentChatDebug

    model_config = ConfigDict(populate_by_name=True)
