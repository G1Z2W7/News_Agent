from pydantic import BaseModel, ConfigDict, Field


class PendingActionPayload(BaseModel):
    action_id: str = Field(..., alias="actionId")
    tool_name: str = Field(..., alias="toolName")
    arguments: dict
    confirmation_message: str = Field(..., alias="confirmationMessage")
    status: str

    model_config = ConfigDict(populate_by_name=True)


class ActionDecisionResponse(BaseModel):
    success: bool
    action_id: str = Field(..., alias="actionId")
    status: str
    reply: str
    error: str | None = None

    model_config = ConfigDict(populate_by_name=True)
