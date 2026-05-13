from typing import Any

from pydantic import BaseModel, Field, ConfigDict


class ToolCallRecord(BaseModel):
    tool_name: str = Field(..., alias="toolName")
    arguments: dict[str, Any]
    success: bool
    error: str | None = None

    model_config = ConfigDict(
        populate_by_name=True
    )


class ToolExecutionResult(BaseModel):
    success: bool
    tool_name: str = Field(..., alias="toolName")
    data: Any = None
    error: str | None = None

    model_config = ConfigDict(
        populate_by_name=True
    )


class ToolObservation(BaseModel):
    tool_call_id: str = Field(..., alias="toolCallId")
    tool_name: str = Field(..., alias="toolName")
    arguments: dict[str, Any]
    success: bool
    result: Any = None
    error: str | None = None

    model_config = ConfigDict(
        populate_by_name=True
    )