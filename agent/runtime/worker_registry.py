from agent.runtime.workers.analysis_worker import AnalysisWorker
from agent.runtime.workers.research_worker import ResearchWorker
from agent.runtime.workers.verifier_worker import VerifierWorker
from agent.runtime.workers.writer_worker import WriterWorker


class WorkerRegistry:
    def __init__(self, *, llm_provider, tool_executor, task_observer):
        self.llm_provider = llm_provider
        self.tool_executor = tool_executor
        self.task_observer = task_observer
        self._workers = {
            "research_worker": ResearchWorker(
                llm_provider=llm_provider,
                tool_executor=tool_executor,
                task_observer=task_observer,
            ),
            "analysis_worker": AnalysisWorker(
                llm_provider=llm_provider,
                tool_executor=tool_executor,
                task_observer=task_observer,
            ),
            "writer_worker": WriterWorker(
                llm_provider=llm_provider,
                tool_executor=tool_executor,
                task_observer=task_observer,
            ),
            "verifier_worker": VerifierWorker(
                llm_provider=llm_provider,
                tool_executor=tool_executor,
                task_observer=task_observer,
            ),
        }

    def get(self, worker_type: str):
        return self._workers.get(worker_type)

    def resolve_worker_type(self, primitive: str, strategy: str | None) -> str:
        if primitive in {"retrieve", "read", "expand"}:
            return "research_worker"
        if primitive == "analyze":
            return "analysis_worker"
        if primitive == "synthesize":
            return "writer_worker"
        if primitive == "verify":
            return "verifier_worker"
        return "research_worker"
