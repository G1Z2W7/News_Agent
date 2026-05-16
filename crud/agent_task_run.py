import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_task_run import AgentTaskRun


def _safe_json_dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


async def create_task_run(
    db: AsyncSession,
    run_id: str,
    session_id: str,
    user_id: int | None,
    user_goal: str,
    planner_input: dict[str, Any] | None = None,
    planner_output: dict[str, Any] | None = None,
) -> AgentTaskRun:
    row = AgentTaskRun(
        run_id=run_id,
        session_id=session_id,
        user_id=user_id,
        user_goal=user_goal,
        planner_input_json=_safe_json_dumps(planner_input),
        planner_output_json=_safe_json_dumps(planner_output),
        normalized_goal_json=_safe_json_dumps({"goal": user_goal}),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def get_task_run_by_run_id(db: AsyncSession, run_id: str) -> AgentTaskRun | None:
    stmt = select(AgentTaskRun).where(AgentTaskRun.run_id == run_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def mark_task_run_running(db: AsyncSession, row: AgentTaskRun) -> AgentTaskRun:
    row.status = "running"
    row.started_at = datetime.now()
    row.error_message = None
    await db.commit()
    await db.refresh(row)
    return row


async def mark_task_run_succeeded(
    db: AsyncSession,
    row: AgentTaskRun,
    final_result: dict[str, Any] | None = None,
    degraded_reason: str | None = None,
) -> AgentTaskRun:
    row.status = "partially_succeeded" if degraded_reason else "succeeded"
    row.finished_at = datetime.now()
    row.degraded_reason = (degraded_reason or "")[:4000] or None
    row.final_result_json = _safe_json_dumps(final_result)
    row.error_message = None
    await db.commit()
    await db.refresh(row)
    return row


async def mark_task_run_failed(
    db: AsyncSession,
    row: AgentTaskRun,
    error_message: str,
    final_result: dict[str, Any] | None = None,
) -> AgentTaskRun:
    row.status = "failed"
    row.finished_at = datetime.now()
    row.error_message = error_message[:4000]
    row.final_result_json = _safe_json_dumps(final_result)
    await db.commit()
    await db.refresh(row)
    return row


async def increment_task_run_replan_count(db: AsyncSession, row: AgentTaskRun) -> AgentTaskRun:
    row.replan_count = int(row.replan_count or 0) + 1
    await db.commit()
    await db.refresh(row)
    return row


async def update_task_run_supervisor_state(
    db: AsyncSession,
    row: AgentTaskRun,
    *,
    supervisor_state: dict[str, Any] | None = None,
    last_observation: dict[str, Any] | None = None,
    active_worker_count: int | None = None,
    degraded_reason: str | None = None,
) -> AgentTaskRun:
    if supervisor_state is not None:
        row.supervisor_state_json = _safe_json_dumps(supervisor_state)
    if last_observation is not None:
        row.last_observation_json = _safe_json_dumps(last_observation)
    if active_worker_count is not None:
        row.active_worker_count = max(0, int(active_worker_count))
    if degraded_reason is not None:
        row.degraded_reason = (degraded_reason or "")[:4000] or None
    await db.commit()
    await db.refresh(row)
    return row
