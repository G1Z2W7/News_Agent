from typing import Any

from agent.runtime.task_observer import TaskObserver
from agent.runtime.task_types import resolve_task_signature
from agent.runtime.workers.base_worker import BaseWorker
from agent.schemas.worker import WorkerExecutionContext, WorkerExecutionResult


class VerifierWorker(BaseWorker):
    worker_type = "verifier_worker"
    supported_primitives = {"verify"}

    async def execute(
        self,
        context: WorkerExecutionContext,
        *,
        node: Any,
        completed_outputs: dict[str, dict[str, Any]],
        step_no: int,
    ) -> WorkerExecutionResult:
        primitive, strategy = resolve_task_signature(context.primitive, context.strategy)
        dependency_payloads = self._collect_dependency_outputs(node, completed_outputs)
        synthesis = await self.llm_provider.synthesize_complex_task(
            user_message=context.goal,
            goal=context.objective,
            artifacts=dependency_payloads,
            context_messages=[],
            memory_context=context.memory_context,
        )
        output = synthesis if isinstance(synthesis, dict) else {"reply": str(synthesis)}
        output.setdefault("verified", True)
        observation = self.task_observer.observe_success(primitive, strategy, output)
        return WorkerExecutionResult(status="succeeded", output=output, observation=observation)

    def _collect_dependency_outputs(self, node: Any, completed_outputs: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        import json

        dependencies = json.loads(node.dependencies_json) if node.dependencies_json else []
        refs_by_task = {item.get("taskId"): item for item in self._parse_artifact_refs(node) if item.get("taskId")}
        result: list[dict[str, Any]] = []
        for dep in dependencies:
            if dep not in completed_outputs:
                continue
            payload = completed_outputs[dep]
            ref = refs_by_task.get(dep)
            selected = self._extract_artifact_path(payload, ref.get("path")) if ref else payload
            result.append(
                {
                    "nodeId": dep,
                    "alias": (ref or {}).get("alias"),
                    "path": (ref or {}).get("path"),
                    "content": selected,
                }
            )
        return result

    def _parse_artifact_refs(self, node: Any) -> list[dict[str, Any]]:
        import json

        if not getattr(node, "artifact_refs_json", None):
            return []
        try:
            value = json.loads(node.artifact_refs_json)
            return value if isinstance(value, list) else []
        except json.JSONDecodeError:
            return []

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
