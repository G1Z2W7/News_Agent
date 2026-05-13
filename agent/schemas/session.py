from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class AgentSessionCreateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=100)


class AgentSessionItem(BaseModel):
    session_id: str = Field(..., alias="sessionId")
    title: str
    summary: str = ""
    updated_at: datetime = Field(..., alias="updatedAt")
    created_at: datetime = Field(..., alias="createdAt")
    message_count: int = Field(0, alias="messageCount")
    last_message_preview: str = Field("", alias="lastMessagePreview")

    model_config = ConfigDict(populate_by_name=True)


class AgentSessionListResponse(BaseModel):
    items: list[AgentSessionItem]

    model_config = ConfigDict(populate_by_name=True)


class AgentSessionMessageItem(BaseModel):
    role: str
    content: str
    created_at: datetime = Field(..., alias="createdAt")

    model_config = ConfigDict(populate_by_name=True)


class AgentSessionMessagesResponse(BaseModel):
    session_id: str = Field(..., alias="sessionId")
    title: str
    items: list[AgentSessionMessageItem]

    model_config = ConfigDict(populate_by_name=True)


class AgentSessionCreateResponse(BaseModel):
    session_id: str = Field(..., alias="sessionId")
    title: str

    model_config = ConfigDict(populate_by_name=True)
