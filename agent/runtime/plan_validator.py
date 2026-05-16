from collections import defaultdict, deque
from typing import Any

from agent.runtime.task_types import (
    EXECUTION_MODES,
    TERMINAL_COMPLEX_TASK_TYPES,
    is_generic_task_type,
    is_supported_strategy,
    is_supported_task_type,
    resolve_task_signature,
)
from agent.schemas.task import ComplexTaskPlan, TaskPlanValidationResult


class PlanValidator:
    MAX_TASKS = 8

    def validate(self, raw_plan: dict[str, Any]) -> TaskPlanValidationResult:
        errors: list[str] = []

        try:
            plan = ComplexTaskPlan.model_validate(raw_plan)
        except Exception as exc:
            return TaskPlanValidationResult(valid=False, errors=[f"planner 输出结构非法: {exc}"])

        if plan.complexity != "complex":
            return TaskPlanValidationResult(valid=False, errors=["当前计划并未被判定为复杂任务"])

        if not plan.tasks:
            errors.append("复杂任务计划不能为空")

        if len(plan.tasks) > self.MAX_TASKS:
            errors.append(f"复杂任务节点数量不能超过 {self.MAX_TASKS}")

        ids = [item.task_id for item in plan.tasks]
        if len(ids) != len(set(ids)):
            errors.append("任务节点 id 必须唯一")

        node_map = {item.task_id: item for item in plan.tasks}
        for task in plan.tasks:
            if not is_supported_task_type(task.task_type):
                errors.append(f"不支持的任务类型: {task.task_type}")
                continue

            primitive, strategy = resolve_task_signature(task.task_type, task.strategy)
            if is_generic_task_type(task.task_type) and not is_supported_strategy(task.task_type, strategy):
                errors.append(f"任务节点 {task.task_id} 的 strategy 非法: {task.strategy}")

            for dep in task.dependencies:
                if dep not in node_map:
                    errors.append(f"节点 {task.task_id} 依赖不存在的节点 {dep}")

            if task.execution_mode not in EXECUTION_MODES:
                errors.append(f"节点 {task.task_id} 的 executionMode 非法")

            if task.retry_policy.max_retries > 0 and primitive in {"synthesize", "verify"}:
                errors.append(f"节点 {task.task_id} 当前不允许为 {primitive} 配置自动重试")

            for ref in task.artifact_refs:
                if ref.task_id not in node_map:
                    errors.append(f"节点 {task.task_id} 引用了不存在的 artifact 来源节点 {ref.task_id}")
                    continue
                if ref.task_id not in task.dependencies:
                    errors.append(f"节点 {task.task_id} 的 artifactRef {ref.task_id} 必须同时出现在 dependencies 中")
                if ref.path and not self._is_valid_artifact_path(ref.path):
                    errors.append(f"节点 {task.task_id} 的 artifactRef.path 非法: {ref.path}")

            if primitive in {"read", "expand"} and not self._has_any_upstream_reference(task):
                errors.append(f"节点 {task.task_id} 缺少上游 artifact 引用或显式输入")

            if primitive == "synthesize" and "报告" in plan.goal and strategy != "report":
                errors.append(f"节点 {task.task_id} 需要使用 report strategy 生成报告")

        if not errors and self._has_cycle(plan):
            errors.append("任务依赖图存在循环依赖")

        if not any(self._is_terminal(task.task_type) for task in plan.tasks):
            errors.append("计划缺少可收敛的终点节点")

        if "报告" in plan.goal and not any(self._is_report_node(task.task_type, task.strategy) for task in plan.tasks):
            errors.append("用户目标要求报告，但计划缺少报告汇总节点")

        return TaskPlanValidationResult(valid=not errors, errors=errors)

    def _is_terminal(self, task_type: str) -> bool:
        primitive, _strategy = resolve_task_signature(task_type, None)
        return task_type in TERMINAL_COMPLEX_TASK_TYPES or primitive in TERMINAL_COMPLEX_TASK_TYPES

    def _is_report_node(self, task_type: str, strategy: str | None) -> bool:
        primitive, resolved_strategy = resolve_task_signature(task_type, strategy)
        return task_type == "report_synthesis" or (primitive == "synthesize" and resolved_strategy == "report")

    def _has_any_upstream_reference(self, task) -> bool:
        if task.artifact_refs:
            return True
        input_payload = task.input or {}
        return any(key in input_payload for key in {"fromTask", "newsId", "newsIds"})

    def _is_valid_artifact_path(self, path: str) -> bool:
        if ".." in path:
            return False
        return all(part.strip() for part in path.split("."))

    def _has_cycle(self, plan: ComplexTaskPlan) -> bool:
        indegree: dict[str, int] = {}
        graph: dict[str, list[str]] = defaultdict(list)
        for task in plan.tasks:
            indegree.setdefault(task.task_id, 0)
            for dep in task.dependencies:
                graph[dep].append(task.task_id)
                indegree[task.task_id] = indegree.get(task.task_id, 0) + 1

        queue = deque([node_id for node_id, degree in indegree.items() if degree == 0])
        visited = 0
        while queue:
            current = queue.popleft()
            visited += 1
            for nxt in graph[current]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
        return visited != len(indegree)
