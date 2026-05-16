from agent.runtime.supervisor_runtime import SupervisorRuntime
from agent.schemas.task import ComplexTaskExecutionResult, ComplexTaskPlan


class TaskOrchestrator:
    def __init__(
        self,
        llm_provider,
        db,
        current_user,
        session_id: str,
        run_id: str,
        user_message: str,
        context_messages: list[dict] | None = None,
        memory_context: str | None = None,
    ):
        self.supervisor = SupervisorRuntime(
            llm_provider=llm_provider,
            db=db,
            current_user=current_user,
            session_id=session_id,
            run_id=run_id,
            user_message=user_message,
            context_messages=context_messages or [],
            memory_context=memory_context,
        )

    async def execute(self, plan: ComplexTaskPlan) -> ComplexTaskExecutionResult:
        return await self.supervisor.execute(plan)
