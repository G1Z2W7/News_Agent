import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_task_node import AgentTaskNode


def _safe_json_dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


async def create_task_nodes(
    db: AsyncSession,
    task_run_id: int,
    tasks: list[dict[str, Any]],
) -> list[AgentTaskNode]:
    rows: list[AgentTaskNode] = []
    for task in tasks:
        row = AgentTaskNode(
            task_run_id=task_run_id,
            node_key=task["id"],
            node_type=task["type"],
            strategy=task.get("strategy"),
            objective=task["objective"],
            dependencies_json=_safe_json_dumps(task.get("dependencies", [])),
            execution_mode=task.get("executionMode", "serial"),
            worker_type=task.get("workerType"),
            expected_output=task.get("expectedOutput"),
            artifact_refs_json=_safe_json_dumps(task.get("artifactRefs", [])),
            retry_policy_json=_safe_json_dumps(task.get("retryPolicy")),
            input_json=_safe_json_dumps(task.get("input")),
        )
        db.add(row)
        rows.append(row)
    await db.commit()
    for row in rows:
        await db.refresh(row)
    return rows


async def create_task_node(
    db: AsyncSession,
    task_run_id: int,
    task: dict[str, Any],
    *,
    parent_node_id: int | None = None,
) -> AgentTaskNode:
    row = AgentTaskNode(
        task_run_id=task_run_id,
        parent_node_id=parent_node_id,
        node_key=task["id"],
        node_type=task["type"],
        strategy=task.get("strategy"),
        objective=task["objective"],
        dependencies_json=_safe_json_dumps(task.get("dependencies", [])),
        execution_mode=task.get("executionMode", "serial"),
        worker_type=task.get("workerType"),
        expected_output=task.get("expectedOutput"),
        artifact_refs_json=_safe_json_dumps(task.get("artifactRefs", [])),
        retry_policy_json=_safe_json_dumps(task.get("retryPolicy")),
        input_json=_safe_json_dumps(task.get("input")),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def list_task_nodes_by_run_id(db: AsyncSession, task_run_id: int) -> list[AgentTaskNode]:
    stmt = (
        select(AgentTaskNode)
        .where(AgentTaskNode.task_run_id == task_run_id)
        .order_by(AgentTaskNode.id.asc())
        .execution_options(populate_existing=True)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_task_node_by_key(db: AsyncSession, task_run_id: int, node_key: str) -> AgentTaskNode | None:
    stmt = select(AgentTaskNode).where(
        AgentTaskNode.task_run_id == task_run_id,
        AgentTaskNode.node_key == node_key,
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def mark_task_node_running(
    db: AsyncSession,
    row: AgentTaskNode,
    *,
    worker_type: str | None = None,
    worker_run_id: str | None = None,
) -> AgentTaskNode:
    row.status = "running"
    row.dispatch_status = "dispatched"
    row.started_at = datetime.now()
    row.finished_at = None
    row.error_message = None
    if worker_type:
        row.worker_type = worker_type
        row.assigned_worker = worker_type
    if worker_run_id:
        row.worker_run_id = worker_run_id
    await db.commit()
    await db.refresh(row)
    return row


async def mark_task_node_retry_pending(
    db: AsyncSession,
    row: AgentTaskNode,
    error_message: str,
    *,
    failure_type: str | None = None,
    observation: dict[str, Any] | None = None,
) -> AgentTaskNode:
    row.status = "pending"
    row.dispatch_status = "queued"
    row.retry_count = int(row.retry_count or 0) + 1
    row.finished_at = None
    row.error_message = error_message[:4000]
    row.failure_type = failure_type
    row.observation_json = _safe_json_dumps(observation)
    await db.commit()
    await db.refresh(row)
    return row


async def mark_task_node_succeeded(
    db: AsyncSession,
    row: AgentTaskNode,
    output: dict[str, Any] | None = None,
    *,
    observation: dict[str, Any] | None = None,
) -> AgentTaskNode:
    row.status = "succeeded"
    row.dispatch_status = "completed"
    row.finished_at = datetime.now()
    row.output_json = _safe_json_dumps(output)
    row.observation_json = _safe_json_dumps(observation)
    row.failure_type = None
    row.error_message = None
    await db.commit()
    await db.refresh(row)
    return row


async def mark_task_node_failed(
    db: AsyncSession,
    row: AgentTaskNode,
    error_message: str,
    output: dict[str, Any] | None = None,
    *,
    observation: dict[str, Any] | None = None,
    failure_type: str | None = None,
) -> AgentTaskNode:
    row.status = "failed"
    row.dispatch_status = "failed"
    row.finished_at = datetime.now()
    row.error_message = error_message[:4000]
    row.output_json = _safe_json_dumps(output)
    row.observation_json = _safe_json_dumps(observation)
    row.failure_type = failure_type
    await db.commit()
    await db.refresh(row)
    return row


async def mark_task_node_cancelled(
    db: AsyncSession,
    row: AgentTaskNode,
    *,
    reason: str | None = None,
    observation: dict[str, Any] | None = None,
    failure_type: str | None = None,
    superseded_by_node_id: int | None = None,
) -> AgentTaskNode:
    row.status = "cancelled"
    row.dispatch_status = "completed"
    row.finished_at = datetime.now()
    row.error_message = (reason or "")[:4000] or None
    row.observation_json = _safe_json_dumps(observation)
    row.failure_type = failure_type
    row.superseded_by_node_id = superseded_by_node_id
    await db.commit()
    await db.refresh(row)
    return row


async def update_task_node_dependencies(
    db: AsyncSession,
    row: AgentTaskNode,
    dependencies: list[str],
) -> AgentTaskNode:
    row.dependencies_json = _safe_json_dumps(dependencies)
    await db.commit()
    await db.refresh(row)
    return row
