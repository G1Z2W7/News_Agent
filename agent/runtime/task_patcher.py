from typing import Any

from crud.agent_task_node import create_task_node, mark_task_node_cancelled, update_task_node_dependencies
from crud.agent_task_replan_log import finish_replan_log


class TaskPatcher:
    async def apply_patch(
        self,
        *,
        db,
        task_run_id: int,
        trigger_node,
        patch: dict[str, Any],
        replan_log,
    ) -> list[dict[str, Any]]:
        applied_actions: list[dict[str, Any]] = []
        actions = patch.get("actions") or []
        node_map = patch.get("nodeMap") or {}

        for action in actions:
            action_name = action.get("action")
            if action_name == "replace_task":
                task_payload = action.get("task") or {}
                new_node = await create_task_node(
                    db=db,
                    task_run_id=task_run_id,
                    task=task_payload,
                    parent_node_id=trigger_node.id,
                )
                await mark_task_node_cancelled(
                    db,
                    trigger_node,
                    reason=action.get("reason") or "replaced by replanner",
                    failure_type="replaceable",
                    superseded_by_node_id=new_node.id,
                )
                applied_actions.append({"action": action_name, "taskId": action.get("taskId"), "newTaskId": new_node.node_key})

            elif action_name == "rewire_dependencies":
                task_id = action.get("taskId")
                dependencies = action.get("dependencies") or []
                node = node_map.get(task_id)
                if node:
                    await update_task_node_dependencies(db, node, dependencies)
                    applied_actions.append({"action": action_name, "taskId": task_id, "dependencies": dependencies})

            elif action_name == "drop_optional_dependency":
                task_id = action.get("taskId")
                dependency_task_id = action.get("dependencyTaskId")
                node = node_map.get(task_id)
                if node:
                    import json

                    current_deps = json.loads(node.dependencies_json) if node.dependencies_json else []
                    current_deps = [dep for dep in current_deps if dep != dependency_task_id]
                    await update_task_node_dependencies(db, node, current_deps)
                    applied_actions.append({"action": action_name, "taskId": task_id, "dependencyTaskId": dependency_task_id})

            elif action_name == "mark_degraded":
                task_id = action.get("taskId")
                if task_id == trigger_node.node_key:
                    await mark_task_node_cancelled(
                        db,
                        trigger_node,
                        reason=action.get("reason") or "marked degraded",
                        observation={"status": "degraded"},
                        failure_type="degradable",
                    )
                    applied_actions.append({"action": action_name, "taskId": task_id})

        await finish_replan_log(
            db,
            replan_log,
            status="applied",
            applied_patch={"actions": applied_actions},
        )
        return applied_actions
