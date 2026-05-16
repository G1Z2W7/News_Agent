import logging
import time
from typing import Any
from uuid import uuid4

from config.db_conf import AsyncSessionLocal
from crud.agent_task_node import mark_task_node_failed, mark_task_node_running, mark_task_node_succeeded
from crud.agent_worker_run_log import create_worker_run_log, finish_worker_run_log
from agent.runtime.task_observer import TaskObserver
from agent.runtime.worker_context_builder import WorkerContextBuilder
from agent.runtime.worker_registry import WorkerRegistry
from agent.schemas.worker import WorkerExecutionResult
from agent.tools.registry import ToolRegistry
from agent.runtime.tool_executor import ToolExecutor
from models.agent_task_node import AgentTaskNode

logger = logging.getLogger(__name__)


class WorkerDispatcher:
    def __init__(
        self,
        *,
        llm_provider,
        task_observer: TaskObserver | None = None,
        session_id: str,
        current_user,
        memory_context: str | None = None,
    ):
        self.task_observer = task_observer or TaskObserver()
        self.context_builder = WorkerContextBuilder(
            session_id=session_id,
            user_id=current_user.id if current_user else None,
            memory_context=memory_context,
        )
        self.llm_provider = llm_provider
        self.current_user = current_user
        self.session_id = session_id
        self.user_id = current_user.id if current_user else None

    async def dispatch(
        self,
        *,
        task_run_pk: int,
        task_run_run_id: str,
        plan_goal: str,
        node,
        completed_outputs: dict[str, dict[str, Any]],
        step_no: int,
    ) -> tuple[WorkerExecutionResult, dict[str, Any]]:
        async with AsyncSessionLocal() as db:
            local_node = await db.get(AgentTaskNode, node.id)
            if local_node is None:
                raise ValueError(f"task node {node.id} not found")
            tool_registry = ToolRegistry(db=db, current_user=self.current_user, session_id=self.session_id)
            tool_executor = ToolExecutor(tool_registry)
            registry = WorkerRegistry(
                llm_provider=self.llm_provider,
                tool_executor=tool_executor,
                task_observer=self.task_observer,
            )

            worker_type = getattr(node, "worker_type", None) or registry.resolve_worker_type(node.node_type, getattr(node, "strategy", None))
            worker = registry.get(worker_type)
            if not worker:
                raise ValueError(f"no worker registered for type {worker_type}")

            context = self.context_builder.build(
                task_run_id=task_run_run_id,
                task_run_pk=task_run_pk,
                node=node,
                plan_goal=plan_goal,
                completed_outputs=completed_outputs,
            )
            worker_run_id = uuid4().hex
            worker_log = await create_worker_run_log(
                db,
                worker_run_id=worker_run_id,
                task_run_id=task_run_pk,
                task_node_id=local_node.id,
                worker_type=worker_type,
                input_payload=context.model_dump(mode="json", by_alias=True),
            )
            await mark_task_node_running(db, local_node, worker_type=worker_type, worker_run_id=worker_run_id)

            start = time.monotonic()
            try:
                result = await worker.execute(
                    context,
                    node=node,
                    completed_outputs=completed_outputs,
                    step_no=step_no,
                )
                duration_ms = int((time.monotonic() - start) * 1000)
                observation = result.observation or self.task_observer.observe_success(node.node_type, getattr(node, "strategy", None), result.output)
                await finish_worker_run_log(
                    db,
                    worker_log,
                    status="succeeded",
                    output_payload=result.output,
                    observation=observation,
                )
                await mark_task_node_succeeded(db, local_node, result.output, observation=observation)
                return result, observation
            except Exception as exc:
                duration_ms = int((time.monotonic() - start) * 1000)
                observation = self.task_observer.observe_failure(node.node_type, getattr(node, "strategy", None), str(exc))
                await finish_worker_run_log(
                    db,
                    worker_log,
                    status="failed",
                    output_payload=None,
                    observation=observation,
                    error_message=str(exc),
                )
                await mark_task_node_failed(
                    db,
                    local_node,
                    str(exc),
                    observation=observation,
                    failure_type=observation.get("failureType"),
                )
                logger.warning(
                    "worker_dispatch_failed session_id=%s task_run_id=%s node=%s worker_type=%s duration_ms=%s error=%s",
                    self.session_id,
                    task_run_pk,
                    node.node_key,
                    worker_type,
                    duration_ms,
                    str(exc),
                )
                failure_result = WorkerExecutionResult(status="failed", output={}, observation=observation)
                return failure_result, observation
