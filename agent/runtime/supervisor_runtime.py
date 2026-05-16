from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from crud.agent_task_node import (
    create_task_nodes,
    list_task_nodes_by_run_id,
    mark_task_node_failed,
    mark_task_node_retry_pending,
)
from crud.agent_task_replan_log import create_replan_log
from crud.agent_task_run import (
    create_task_run,
    increment_task_run_replan_count,
    mark_task_run_failed,
    mark_task_run_running,
    mark_task_run_succeeded,
    update_task_run_supervisor_state,
)
from agent.llm.langchain_support import END, LANGGRAPH_AVAILABLE, START, StateGraph
from agent.runtime.replan_validator import ReplanValidator
from agent.runtime.task_artifact_service import TaskArtifactService
from agent.runtime.task_observer import TaskObserver
from agent.runtime.task_patcher import TaskPatcher
from agent.runtime.task_replanner import TaskReplanner
from agent.runtime.task_scheduler import TaskScheduler
from agent.runtime.worker_dispatcher import WorkerDispatcher
from agent.schemas.task import ComplexTaskExecutionResult, ComplexTaskPlan

logger = logging.getLogger(__name__)


class SupervisorRuntime:
    MAX_REPLAN = 2

    def __init__(
        self,
        *,
        llm_provider,
        db,
        current_user,
        session_id: str,
        run_id: str,
        user_message: str,
        context_messages: list[dict] | None = None,
        memory_context: str | None = None,
    ):
        self.llm_provider = llm_provider
        self.db = db
        self.current_user = current_user
        self.session_id = session_id
        self.run_id = run_id
        self.user_message = user_message
        self.context_messages = context_messages or []
        self.memory_context = memory_context
        self.task_scheduler = TaskScheduler()
        self.task_observer = TaskObserver()
        self.task_replanner = TaskReplanner(llm_provider=llm_provider)
        self.replan_validator = ReplanValidator()
        self.task_patcher = TaskPatcher()
        self.worker_dispatcher = WorkerDispatcher(
            llm_provider=llm_provider,
            task_observer=self.task_observer,
            session_id=session_id,
            current_user=current_user,
            memory_context=memory_context,
        )
        self.artifact_service = TaskArtifactService()

    async def execute(self, plan: ComplexTaskPlan) -> ComplexTaskExecutionResult:
        task_run = await create_task_run(
            db=self.db,
            run_id=self.run_id,
            session_id=self.session_id,
            user_id=self.current_user.id if self.current_user else None,
            user_goal=self.user_message,
            planner_input={"message": self.user_message},
            planner_output=plan.model_dump(mode="json", by_alias=True),
        )
        task_run = await mark_task_run_running(self.db, task_run)

        await create_task_nodes(
            db=self.db,
            task_run_id=task_run.id,
            tasks=[item.model_dump(mode="json", by_alias=True) for item in plan.tasks],
        )

        if LANGGRAPH_AVAILABLE:
            return await self._execute_with_langgraph(plan, task_run)
        return await self._execute_legacy(plan, task_run)

    async def _execute_with_langgraph(self, plan: ComplexTaskPlan, task_run) -> ComplexTaskExecutionResult:
        graph = self._build_langgraph()
        state = await graph.ainvoke(
            {
                "plan": plan,
                "task_run": task_run,
                "completed_outputs": {},
                "degraded_nodes": [],
                "status": "running",
                "next": "tick",
                "error": None,
                "result": None,
            }
        )
        return state["result"]

    async def _execute_legacy(self, plan: ComplexTaskPlan, task_run) -> ComplexTaskExecutionResult:
        state = {
            "plan": plan,
            "task_run": task_run,
            "completed_outputs": {},
            "degraded_nodes": [],
            "status": "running",
            "next": "tick",
            "error": None,
            "result": None,
        }
        while state["next"] == "tick":
            state = await self._langgraph_tick(state)
        if state["next"] == "finalize_success":
            state = await self._langgraph_finalize_success(state)
        else:
            state = await self._langgraph_finalize_failure(state)
        return state["result"]

    def _build_langgraph(self):
        builder = StateGraph(dict)
        builder.add_node("tick", self._langgraph_tick)
        builder.add_node("finalize_success", self._langgraph_finalize_success)
        builder.add_node("finalize_failure", self._langgraph_finalize_failure)
        builder.add_edge(START, "tick")
        builder.add_conditional_edges(
            "tick",
            lambda state: state.get("next", "finalize_failure"),
            {
                "tick": "tick",
                "finalize_success": "finalize_success",
                "finalize_failure": "finalize_failure",
            },
        )
        builder.add_edge("finalize_success", END)
        builder.add_edge("finalize_failure", END)
        return builder.compile()

    async def _langgraph_tick(self, state: dict[str, Any]) -> dict[str, Any]:
        plan: ComplexTaskPlan = state["plan"]
        task_run = state["task_run"]
        completed_outputs: dict[str, dict[str, Any]] = state.get("completed_outputs") or {}
        degraded_nodes = set(state.get("degraded_nodes") or [])

        try:
            nodes = await list_task_nodes_by_run_id(self.db, task_run.id)
            node_map = {item.node_key: item for item in nodes}
            pending_nodes = [item for item in nodes if item.status == "pending"]
            if not pending_nodes:
                state["next"] = "finalize_success"
                state["completed_outputs"] = completed_outputs
                state["degraded_nodes"] = sorted(degraded_nodes)
                return state

            ready_nodes = self.task_scheduler.get_ready_nodes(nodes, node_map)
            if not ready_nodes:
                raise ValueError("No executable task nodes remain; the task graph may be blocked.")

            replan_triggered = False
            batches = self.task_scheduler.group_parallelizable_nodes(ready_nodes)
            for batch in batches:
                batch_results = await self._dispatch_batch(
                    task_run=task_run,
                    plan=plan,
                    batch=batch,
                    completed_outputs=completed_outputs,
                )
                await update_task_run_supervisor_state(
                    self.db,
                    task_run,
                    supervisor_state=self._build_supervisor_state(plan, completed_outputs),
                    active_worker_count=0,
                )
                for node, result, observation in batch_results:
                    if result.status == "succeeded":
                        completed_outputs[node.node_key] = result.output
                        await self.artifact_service.create_artifact(
                            db=self.db,
                            task_run_id=task_run.id,
                            node_id=node.id,
                            artifact_key=f"{node.node_key}:{node.node_type}",
                            artifact_type=node.expected_output or node.node_type,
                            title=node.objective[:100],
                            summary=self._build_artifact_summary(result.output),
                            content=result.output,
                        )

                    task_run = await update_task_run_supervisor_state(
                        self.db,
                        task_run,
                        last_observation=observation,
                        supervisor_state=self._build_supervisor_state(plan, completed_outputs),
                        active_worker_count=0,
                    )

                    if observation.get("quality") == "insufficient":
                        handled = await self._handle_insufficient_node(
                            task_run=task_run,
                            plan=plan,
                            trigger_node=node,
                            observation=observation,
                            nodes=nodes,
                            completed_outputs=completed_outputs,
                            degraded_nodes=degraded_nodes,
                        )
                        if handled:
                            replan_triggered = True
                            break
                if replan_triggered:
                    break

            state["task_run"] = task_run
            state["completed_outputs"] = completed_outputs
            state["degraded_nodes"] = sorted(degraded_nodes)
            state["next"] = "tick"
            return state
        except Exception as exc:
            state["task_run"] = task_run
            state["completed_outputs"] = completed_outputs
            state["degraded_nodes"] = sorted(degraded_nodes)
            state["error"] = str(exc)
            state["next"] = "finalize_failure"
            return state

    async def _langgraph_finalize_success(self, state: dict[str, Any]) -> dict[str, Any]:
        plan: ComplexTaskPlan = state["plan"]
        task_run = state["task_run"]
        completed_outputs = state.get("completed_outputs") or {}
        degraded_nodes = set(state.get("degraded_nodes") or [])
        nodes = await list_task_nodes_by_run_id(self.db, task_run.id)
        if any(node.status == "failed" for node in nodes):
            failed_node = next(node for node in nodes if node.status == "failed")
            state["error"] = f"task node {failed_node.node_key} failed"
            state["next"] = "finalize_failure"
            return await self._langgraph_finalize_failure(state)

        artifacts = await self.artifact_service.list_artifacts_payload(self.db, task_run.id)
        reply = self._build_final_reply(completed_outputs, artifacts)
        degraded_reason = None
        if degraded_nodes:
            degraded_reason = f"degraded nodes: {', '.join(sorted(degraded_nodes))}"
        await mark_task_run_succeeded(
            self.db,
            task_run,
            final_result={"reply": reply, "artifactCount": len(artifacts)},
            degraded_reason=degraded_reason,
        )
        status = "partially_succeeded" if degraded_reason else "succeeded"
        state["result"] = ComplexTaskExecutionResult(
            reply=reply,
            status=status,
            taskRunId=task_run.run_id,
            artifacts=artifacts,
            nodeCount=len(nodes),
        )
        state["status"] = status
        return state

    async def _langgraph_finalize_failure(self, state: dict[str, Any]) -> dict[str, Any]:
        task_run = state["task_run"]
        error_message = state.get("error") or "Complex task execution failed."
        nodes = await list_task_nodes_by_run_id(self.db, task_run.id)
        artifacts = await self.artifact_service.list_artifacts_payload(self.db, task_run.id)
        await mark_task_run_failed(
            self.db,
            task_run,
            error_message=error_message,
            final_result={"artifactCount": len(artifacts)},
        )
        state["result"] = ComplexTaskExecutionResult(
            reply=f"Complex task execution failed: {error_message}",
            status="failed",
            taskRunId=task_run.run_id,
            artifacts=artifacts,
            nodeCount=len(nodes),
        )
        state["status"] = "failed"
        return state

    async def _dispatch_batch(
        self,
        *,
        task_run,
        plan: ComplexTaskPlan,
        batch: list[Any],
        completed_outputs: dict[str, dict[str, Any]],
    ) -> list[tuple[Any, Any, dict[str, Any]]]:
        await update_task_run_supervisor_state(
            self.db,
            task_run,
            supervisor_state=self._build_supervisor_state(plan, completed_outputs),
            active_worker_count=len(batch),
        )

        coroutines = [
            self.worker_dispatcher.dispatch(
                task_run_pk=task_run.id,
                task_run_run_id=task_run.run_id,
                plan_goal=plan.goal,
                node=node,
                completed_outputs=completed_outputs,
                step_no=index,
            )
            for index, node in enumerate(batch, start=1)
        ]
        results = await asyncio.gather(*coroutines)
        return [
            (node, worker_result, observation)
            for node, (worker_result, observation) in zip(batch, results, strict=False)
        ]

    async def _handle_insufficient_node(
        self,
        *,
        task_run,
        plan: ComplexTaskPlan,
        trigger_node,
        observation: dict[str, Any],
        nodes: list[Any],
        completed_outputs: dict[str, dict[str, Any]],
        degraded_nodes: set[str],
    ) -> bool:
        if observation.get("failureType") == "retryable" and int(trigger_node.retry_count or 0) < self._max_retries(trigger_node):
            await mark_task_node_retry_pending(
                self.db,
                trigger_node,
                observation.get("error") or "retryable insufficient output",
                failure_type=observation.get("failureType"),
                observation=observation,
            )
            return True

        downstream_nodes = self._find_downstream_nodes(nodes, trigger_node.node_key)
        if int(task_run.replan_count or 0) >= self.MAX_REPLAN:
            if observation.get("failureType") == "degradable":
                degraded_nodes.add(trigger_node.node_key)
                return False
            raise ValueError(f"replan limit reached for node {trigger_node.node_key}")

        replan_log = await create_replan_log(
            self.db,
            task_run_id=task_run.id,
            trigger_node_id=trigger_node.id,
            observation=observation,
            planner_input={
                "goal": plan.goal,
                "triggerNode": trigger_node.node_key,
                "downstream": [node.node_key for node in downstream_nodes],
            },
        )
        patch = await self.task_replanner.generate_patch(
            plan_goal=plan.goal,
            trigger_node=trigger_node,
            observation=observation,
            downstream_nodes=downstream_nodes,
            completed_outputs=completed_outputs,
        )
        if not patch:
            if observation.get("failureType") == "degradable":
                degraded_nodes.add(trigger_node.node_key)
                return False
            raise ValueError(f"unable to replan node {trigger_node.node_key}")

        known_task_ids = {node.node_key for node in nodes}
        valid, errors = self.replan_validator.validate(patch, known_task_ids=known_task_ids)
        if not valid:
            await mark_task_node_failed(
                self.db,
                trigger_node,
                "; ".join(errors),
                observation=observation,
                failure_type="fatal",
            )
            raise ValueError(f"invalid replan patch: {errors}")

        applied_actions = await self.task_patcher.apply_patch(
            db=self.db,
            task_run_id=task_run.id,
            trigger_node=trigger_node,
            patch={**patch, "nodeMap": {node.node_key: node for node in nodes}},
            replan_log=replan_log,
        )
        task_run = await increment_task_run_replan_count(self.db, task_run)
        await update_task_run_supervisor_state(
            self.db,
            task_run,
            supervisor_state={
                "goal": plan.goal,
                "lastPatch": applied_actions,
                "replanCount": int(task_run.replan_count or 0),
            },
            last_observation=observation,
            active_worker_count=0,
        )
        if observation.get("failureType") == "degradable":
            degraded_nodes.add(trigger_node.node_key)
        return True

    def _find_downstream_nodes(self, nodes: list[Any], node_key: str) -> list[Any]:
        result = []
        for node in nodes:
            if node.node_key == node_key:
                continue
            deps = self._parse_json(node.dependencies_json) or []
            if node_key in deps:
                result.append(node)
        return result

    def _build_supervisor_state(self, plan: ComplexTaskPlan, completed_outputs: dict[str, dict[str, Any]]) -> dict[str, Any]:
        return {
            "goal": plan.goal,
            "completed": list(completed_outputs.keys()),
        }

    def _build_final_reply(self, completed_outputs: dict[str, dict[str, Any]], artifacts: list[dict[str, Any]]) -> str:
        for _node_key, output in reversed(list(completed_outputs.items())):
            if isinstance(output, dict) and output.get("reply"):
                return str(output["reply"])
        if artifacts:
            last = artifacts[-1].get("summary")
            if last:
                return last
        return "Complex task execution finished."

    def _build_artifact_summary(self, output: dict[str, Any]) -> str:
        if "reply" in output and output["reply"]:
            return str(output["reply"])[:200]
        if "list" in output and isinstance(output["list"], list):
            return f"Produced {len(output['list'])} items"
        if "relatedNews" in output and isinstance(output["relatedNews"], list):
            return f"Produced {len(output['relatedNews'])} related items"
        return json.dumps(output, ensure_ascii=False, default=str)[:200]

    def _max_retries(self, node) -> int:
        retry_policy = self._parse_json(node.retry_policy_json) or {}
        return int((retry_policy or {}).get("maxRetries", 0) or 0)

    def _parse_json(self, text: str | None) -> Any:
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None
