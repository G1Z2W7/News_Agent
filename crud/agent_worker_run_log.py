import json
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_worker_run_log import AgentWorkerRunLog


def _safe_json_dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


async def create_worker_run_log(
    db: AsyncSession,
    *,
    worker_run_id: str,
    task_run_id: int,
    task_node_id: int,
    worker_type: str,
    input_payload: dict[str, Any] | None = None,
) -> AgentWorkerRunLog:
    row = AgentWorkerRunLog(
        worker_run_id=worker_run_id,
        task_run_id=task_run_id,
        task_node_id=task_node_id,
        worker_type=worker_type,
        status="running",
        input_json=_safe_json_dumps(input_payload),
        started_at=datetime.now(),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def finish_worker_run_log(
    db: AsyncSession,
    row: AgentWorkerRunLog,
    *,
    status: str,
    output_payload: dict[str, Any] | None = None,
    observation: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> AgentWorkerRunLog:
    row.status = status
    row.output_json = _safe_json_dumps(output_payload)
    row.observation_json = _safe_json_dumps(observation)
    row.error_message = (error_message or "")[:4000] or None
    row.finished_at = datetime.now()
    await db.commit()
    await db.refresh(row)
    return row
