from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class TaskArtifactRef(BaseModel):
    task_id: str = Field(..., alias="taskId")
    path: str | None = None
    alias: str | None = None
    required: bool = True

    model_config = ConfigDict(populate_by_name=True)


class TaskRetryPolicy(BaseModel):
    max_retries: int = Field(default=0, alias="maxRetries", ge=0, le=2)
    fallback: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class ComplexTaskPlanTask(BaseModel):
    task_id: str = Field(..., alias="id")
    task_type: str = Field(..., alias="type")
    strategy: str | None = None
    objective: str
    dependencies: list[str] = Field(default_factory=list)
    execution_mode: Literal["serial", "parallel"] = Field(default="serial", alias="executionMode")
    expected_output: str | None = Field(default=None, alias="expectedOutput")
    artifact_refs: list[TaskArtifactRef] = Field(default_factory=list, alias="artifactRefs")
    retry_policy: TaskRetryPolicy = Field(default_factory=TaskRetryPolicy, alias="retryPolicy")
    input: dict[str, Any] | None = None

    model_config = ConfigDict(populate_by_name=True)


class ComplexTaskPlan(BaseModel):
    goal: str
    complexity: Literal["simple", "complex"]
    deliverable: str | None = None
    reason: str | None = None
    tasks: list[ComplexTaskPlanTask] = Field(default_factory=list)

    model_config = ConfigDict(populate_by_name=True)


class TaskPlanValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)


class ComplexTaskExecutionResult(BaseModel):
    reply: str
    status: str
    task_run_id: str = Field(..., alias="taskRunId")
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    node_count: int = Field(default=0, alias="nodeCount")

    model_config = ConfigDict(populate_by_name=True)
