from typing import Any

from agent.schemas.replan import ReplanPatch


class TaskReplanner:
    def __init__(self, llm_provider=None):
        self.llm_provider = llm_provider

    async def generate_patch(
        self,
        *,
        plan_goal: str,
        trigger_node,
        observation: dict[str, Any],
        downstream_nodes: list[Any],
        completed_outputs: dict[str, dict[str, Any]],
    ) -> dict[str, Any] | None:
        failure_type = observation.get("failureType")
        replan_hint = observation.get("replanHint")

        if failure_type == "degradable" and replan_hint == "drop_optional_dependency":
            return ReplanPatch(
                reason=f"degrade node {trigger_node.node_key} because optional output is unavailable",
                targetTaskId=trigger_node.node_key,
                actions=[
                    {
                        "action": "mark_degraded",
                        "taskId": trigger_node.node_key,
                        "reason": observation.get("error") or "optional dependency unavailable",
                    },
                    *[
                        {
                            "action": "drop_optional_dependency",
                            "taskId": node.node_key,
                            "dependencyTaskId": trigger_node.node_key,
                            "reason": "drop optional degraded dependency",
                        }
                        for node in downstream_nodes
                    ],
                ],
            ).model_dump(mode="json", by_alias=True)

        if failure_type == "replaceable" and trigger_node.node_type == "read" and trigger_node.strategy == "public_news_batch_detail":
            dependencies = self._parse_json(trigger_node.dependencies_json) or []
            artifact_refs = self._parse_json(trigger_node.artifact_refs_json) or []
            retry_policy = self._parse_json(trigger_node.retry_policy_json) or {"maxRetries": 0}
            input_payload = self._parse_json(trigger_node.input_json) or {}
            take = input_payload.get("take", [0, 1, 2])
            if take == "all":
                take = [0, 1, 2]
            replacement_task_id = f"{trigger_node.node_key}_single"
            return ReplanPatch(
                reason="replace batch detail with single detail to reduce failure surface",
                targetTaskId=trigger_node.node_key,
                actions=[
                    {
                        "action": "replace_task",
                        "taskId": trigger_node.node_key,
                        "task": {
                            "id": replacement_task_id,
                            "type": "read",
                            "strategy": "public_news_detail",
                            "objective": f"{trigger_node.objective}（降级为单条详情）",
                            "dependencies": dependencies,
                            "executionMode": "serial",
                            "expectedOutput": "news_detail",
                            "artifactRefs": artifact_refs,
                            "retryPolicy": retry_policy,
                            "input": {"fromTask": dependencies[0] if dependencies else None, "sourceIndex": 0 if not take else take[0]},
                        },
                    },
                    *[
                        {
                            "action": "rewire_dependencies",
                            "taskId": node.node_key,
                            "dependencies": [replacement_task_id if dep == trigger_node.node_key else dep for dep in self._parse_json(node.dependencies_json) or []],
                        }
                        for node in downstream_nodes
                    ],
                ],
            ).model_dump(mode="json", by_alias=True)

        return None

    def _parse_json(self, text: str | None) -> Any:
        import json

        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None
