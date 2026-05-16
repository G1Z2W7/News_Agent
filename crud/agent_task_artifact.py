import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_task_artifact import AgentTaskArtifact


def _safe_json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


async def create_task_artifact(
        db: AsyncSession,
        task_run_id: int,
        node_id: int,
        artifact_key: str,
        artifact_type: str,
        content: dict[str, Any] | list[Any],
        title: str | None = None,
        summary: str | None = None,
) -> AgentTaskArtifact:
    row = AgentTaskArtifact(
        task_run_id=task_run_id,
        node_id=node_id,
        artifact_key=artifact_key,
        artifact_type=artifact_type,
        title=title,
        content_json=_safe_json_dumps(content),
        summary=(summary or "")[:4000] or None,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def list_task_artifacts_by_run_id(db: AsyncSession, task_run_id: int) -> list[AgentTaskArtifact]:
    stmt = select(AgentTaskArtifact).where(
        AgentTaskArtifact.task_run_id == task_run_id
    ).order_by(AgentTaskArtifact.id.asc())
    result = await db.execute(stmt)
    return list(result.scalars().all())
