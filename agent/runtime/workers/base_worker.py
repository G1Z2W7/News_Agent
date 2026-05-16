from abc import ABC, abstractmethod
from typing import Any

from agent.runtime.task_observer import TaskObserver
from agent.schemas.worker import WorkerExecutionContext, WorkerExecutionResult


class BaseWorker(ABC):
    worker_type: str = "base_worker"
    supported_primitives: set[str] = set()

    def __init__(self, *, llm_provider, tool_executor, task_observer: TaskObserver | None = None):
        self.llm_provider = llm_provider
        self.tool_executor = tool_executor
        self.task_observer = task_observer or TaskObserver()

    def supports(self, primitive: str) -> bool:
        return primitive in self.supported_primitives

    @abstractmethod
    async def execute(
        self,
        context: WorkerExecutionContext,
        *,
        node: Any,
        completed_outputs: dict[str, dict[str, Any]],
        step_no: int,
    ) -> WorkerExecutionResult:
        raise NotImplementedError
