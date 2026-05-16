from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WorkerExecutionContext(BaseModel):
    task_run_id: str = Field(..., alias="taskRunId")
    task_run_pk: int = Field(..., alias="taskRunPk")
    task_id: str = Field(..., alias="taskId")
    goal: str
    primitive: str
    strategy: str | None = None
    objective: str
    constraints: dict[str, Any] = Field(default_factory=dict)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    tool_scope: list[str] = Field(default_factory=list, alias="toolScope")
    retry_policy: dict[str, Any] = Field(default_factory=dict, alias="retryPolicy")
    input_payload: dict[str, Any] = Field(default_factory=dict, alias="inputPayload")
    memory_context: str | None = Field(default=None, alias="memoryContext")
    session_context: dict[str, Any] = Field(default_factory=dict, alias="sessionContext")

    model_config = ConfigDict(populate_by_name=True)


class WorkerExecutionResult(BaseModel):
    status: str
    output: dict[str, Any] = Field(default_factory=dict)
    observation: dict[str, Any] = Field(default_factory=dict)
    tool_logs: list[dict[str, Any]] = Field(default_factory=list, alias="toolLogs")
    risks: list[str] = Field(default_factory=list)
    handoff_ready: bool = Field(default=True, alias="handoffReady")

    model_config = ConfigDict(populate_by_name=True)
