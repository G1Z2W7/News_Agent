import json
from typing import Any

from agent.schemas.worker import WorkerExecutionContext


class WorkerContextBuilder:
    def __init__(self, *, session_id: str, user_id: int | None, memory_context: str | None = None):
        self.session_id = session_id
        self.user_id = user_id
        self.memory_context = memory_context

    def build(
        self,
        *,
        task_run_id: str,
        task_run_pk: int,
        node,
        plan_goal: str,
        completed_outputs: dict[str, dict[str, Any]],
    ) -> WorkerExecutionContext:
        artifacts = self._collect_artifacts(node, completed_outputs)
        constraints = {
            "executionMode": getattr(node, "execution_mode", "serial"),
        }
        retry_policy = self._parse_json(getattr(node, "retry_policy_json", None)) or {}
        input_payload = self._parse_json(getattr(node, "input_json", None)) or {}
        tool_scope = self._build_tool_scope(getattr(node, "node_type", ""), getattr(node, "strategy", None))
        return WorkerExecutionContext(
            taskRunId=task_run_id,
            taskRunPk=task_run_pk,
            taskId=node.node_key,
            goal=plan_goal,
            primitive=getattr(node, "node_type", ""),
            strategy=getattr(node, "strategy", None),
            objective=node.objective,
            constraints=constraints,
            artifacts=artifacts,
            toolScope=tool_scope,
            retryPolicy=retry_policy,
            inputPayload=input_payload,
            memoryContext=self.memory_context,
            sessionContext={"sessionId": self.session_id, "userId": self.user_id},
        )

    def _collect_artifacts(self, node, completed_outputs: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        refs = self._parse_json(getattr(node, "artifact_refs_json", None)) or []
        dependencies = self._parse_json(getattr(node, "dependencies_json", None)) or []
        refs_by_task = {item.get("taskId"): item for item in refs if item.get("taskId")}
        result: list[dict[str, Any]] = []
        for dep in dependencies:
            payload = completed_outputs.get(dep)
            if payload is None:
                continue
            ref = refs_by_task.get(dep)
            selected = self._extract_artifact_path(payload, ref.get("path")) if ref else payload
            result.append(
                {
                    "alias": (ref or {}).get("alias"),
                    "path": (ref or {}).get("path"),
                    "content": selected,
                }
            )
        return result

    def _build_tool_scope(self, node_type: str, strategy: str | None) -> list[str]:
        if node_type in {"retrieve", "read", "expand"}:
            return ["news.list", "news.get_detail", "news.batch_get_detail"]
        return []

    def _parse_json(self, text: str | None) -> Any:
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None

    def _extract_artifact_path(self, payload: Any, path: str | None) -> Any:
        if not path:
            return payload
        current = payload
        for part in path.split("."):
            if isinstance(current, dict):
                current = current.get(part)
                continue
            if isinstance(current, list) and part.isdigit():
                idx = int(part)
                current = current[idx] if 0 <= idx < len(current) else None
                continue
            return None
        return current
