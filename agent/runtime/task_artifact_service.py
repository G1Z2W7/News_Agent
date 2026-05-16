import json
from typing import Any

from crud.agent_task_artifact import create_task_artifact, list_task_artifacts_by_run_id


class TaskArtifactService:
    async def create_artifact(
        self,
        db,
        task_run_id: int,
        node_id: int,
        artifact_key: str,
        artifact_type: str,
        content: dict[str, Any] | list[Any],
        title: str | None = None,
        summary: str | None = None,
    ):
        return await create_task_artifact(
            db=db,
            task_run_id=task_run_id,
            node_id=node_id,
            artifact_key=artifact_key,
            artifact_type=artifact_type,
            content=content,
            title=title,
            summary=summary,
        )

    async def list_artifacts_payload(self, db, task_run_id: int) -> list[dict[str, Any]]:
        rows = await list_task_artifacts_by_run_id(db, task_run_id)
        result: list[dict[str, Any]] = []
        for row in rows:
            content = json.loads(row.content_json)
            result.append(
                {
                    "artifactKey": row.artifact_key,
                    "artifactType": row.artifact_type,
                    "title": row.title,
                    "summary": row.summary,
                    "content": content,
                    "nodeId": row.node_id,
                }
            )
        return result
