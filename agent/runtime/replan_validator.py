from typing import Any

from agent.schemas.replan import ReplanPatch


class ReplanValidator:
    ALLOWED_ACTIONS = {"replace_task", "insert_after", "rewire_dependencies", "mark_degraded", "drop_optional_dependency"}

    def validate(self, patch_payload: dict[str, Any], *, known_task_ids: set[str]) -> tuple[bool, list[str]]:
        errors: list[str] = []
        try:
            patch = ReplanPatch.model_validate(patch_payload)
        except Exception as exc:
            return False, [f"replan patch schema invalid: {exc}"]

        if patch.target_task_id not in known_task_ids:
            errors.append(f"unknown target task id: {patch.target_task_id}")

        for action in patch.actions:
            if action.action not in self.ALLOWED_ACTIONS:
                errors.append(f"unsupported patch action: {action.action}")
            if action.action in {"replace_task", "mark_degraded", "drop_optional_dependency", "rewire_dependencies"}:
                if action.task_id and action.task_id not in known_task_ids:
                    errors.append(f"patch references unknown task id: {action.task_id}")
            if action.action == "drop_optional_dependency" and action.dependency_task_id not in known_task_ids:
                errors.append(f"drop_optional_dependency references unknown dependency: {action.dependency_task_id}")
            if action.action == "replace_task":
                if action.task is None:
                    errors.append("replace_task must include task payload")
                elif action.task.task_id in known_task_ids:
                    errors.append(f"replacement task id already exists: {action.task.task_id}")
        return not errors, errors
