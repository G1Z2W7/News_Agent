from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AgentDraftPayload(BaseModel):
    draft_id: str = Field(..., alias="draftId")
    version: int
    title: str | None = None
    description: str | None = None
    content: str | None = None
    image: str | None = None
    category_id: int | None = Field(default=None, alias="categoryId")
    category_name: str | None = Field(default=None, alias="categoryName")
    source_news_id: int | None = Field(default=None, alias="sourceNewsId")
    source_news_title: str | None = Field(default=None, alias="sourceNewsTitle")
    status: str
    source_mode: str | None = Field(default=None, alias="sourceMode")
    missing_fields: list[str] = Field(default_factory=list, alias="missingFields")
    updated_at: datetime | None = Field(default=None, alias="updatedAt")

    model_config = ConfigDict(populate_by_name=True)


class AgentDraftResponse(BaseModel):
    session_id: str = Field(..., alias="sessionId")
    draft: AgentDraftPayload | None = None

    model_config = ConfigDict(populate_by_name=True)
