from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ReplanPatchTask(BaseModel):
    task_id: str = Field(..., alias="id")
    task_type: str = Field(..., alias="type")
    strategy: str | None = None
    objective: str
    dependencies: list[str] = Field(default_factory=list)
    execution_mode: Literal["serial", "parallel"] = Field(default="serial", alias="executionMode")
    expected_output: str | None = Field(default=None, alias="expectedOutput")
    artifact_refs: list[dict[str, Any]] = Field(default_factory=list, alias="artifactRefs")
    retry_policy: dict[str, Any] = Field(default_factory=dict, alias="retryPolicy")
    input: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(populate_by_name=True)


class ReplanPatchAction(BaseModel):
    action: Literal["replace_task", "insert_after", "rewire_dependencies", "mark_degraded", "drop_optional_dependency"]
    task_id: str | None = Field(default=None, alias="taskId")
    dependency_task_id: str | None = Field(default=None, alias="dependencyTaskId")
    dependencies: list[str] = Field(default_factory=list)
    reason: str | None = None
    task: ReplanPatchTask | None = None

    model_config = ConfigDict(populate_by_name=True)


class ReplanPatch(BaseModel):
    mode: Literal["patch"] = "patch"
    reason: str
    target_task_id: str = Field(..., alias="targetTaskId")
    actions: list[ReplanPatchAction] = Field(default_factory=list)

    model_config = ConfigDict(populate_by_name=True)
