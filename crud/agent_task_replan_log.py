import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_task_replan_log import AgentTaskReplanLog


def _safe_json_dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


async def create_replan_log(
    db: AsyncSession,
    *,
    task_run_id: int,
    trigger_node_id: int,
    observation: dict[str, Any] | None = None,
    planner_input: dict[str, Any] | None = None,
    planner_output: dict[str, Any] | None = None,
) -> AgentTaskReplanLog:
    row = AgentTaskReplanLog(
        task_run_id=task_run_id,
        trigger_node_id=trigger_node_id,
        status="started",
        observation_json=_safe_json_dumps(observation),
        planner_input_json=_safe_json_dumps(planner_input),
        planner_output_json=_safe_json_dumps(planner_output),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def finish_replan_log(
    db: AsyncSession,
    row: AgentTaskReplanLog,
    *,
    status: str,
    applied_patch: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> AgentTaskReplanLog:
    row.status = status
    row.applied_patch_json = _safe_json_dumps(applied_patch)
    row.error_message = (error_message or "")[:4000] or None
    await db.commit()
    await db.refresh(row)
    return row
