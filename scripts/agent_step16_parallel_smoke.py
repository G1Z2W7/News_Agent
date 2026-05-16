from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import asyncio
from uuid import uuid4

from sqlalchemy import select

from config.db_conf import AsyncSessionLocal, engine
from models.agent_task_run import AgentTaskRun
from models.agent_worker_run_log import AgentWorkerRunLog
from models.users import User
from agent.llm.mock_provider import MockLLMProvider
from agent.runtime.task_orchestrator import TaskOrchestrator
from agent.schemas.task import ComplexTaskPlan


async def main():
    async with AsyncSessionLocal() as db:
        user = await db.get(User, 16)
        if not user:
            raise RuntimeError("user id=16 not found")

        plan = ComplexTaskPlan.model_validate(
            {
                "goal": "parallel public news fetch and report",
                "complexity": "complex",
                "deliverable": "report",
                "tasks": [
                    {
                        "id": "p1",
                        "type": "retrieve",
                        "strategy": "public_news_list",
                        "objective": "fetch headline news",
                        "dependencies": [],
                        "executionMode": "parallel",
                        "expectedOutput": "news_list",
                        "artifactRefs": [],
                        "retryPolicy": {"maxRetries": 0},
                        "input": {"categoryId": 1, "pageSize": 3, "sort": "latest"},
                    },
                    {
                        "id": "p2",
                        "type": "retrieve",
                        "strategy": "public_news_list",
                        "objective": "fetch hot public news",
                        "dependencies": [],
                        "executionMode": "parallel",
                        "expectedOutput": "news_list",
                        "artifactRefs": [],
                        "retryPolicy": {"maxRetries": 0},
                        "input": {"pageSize": 3, "sort": "views"},
                    },
                    {
                        "id": "p3",
                        "type": "synthesize",
                        "strategy": "report",
                        "objective": "write merged report",
                        "dependencies": ["p1", "p2"],
                        "executionMode": "serial",
                        "expectedOutput": "report",
                        "artifactRefs": [
                            {"taskId": "p1", "path": "list", "alias": "headline"},
                            {"taskId": "p2", "path": "list", "alias": "latest"},
                        ],
                        "retryPolicy": {"maxRetries": 0},
                        "input": {},
                    },
                ],
            }
        )
        run_id = uuid4().hex
        result = await TaskOrchestrator(
            llm_provider=MockLLMProvider(),
            db=db,
            current_user=user,
            session_id="parallel_step16_smoke",
            run_id=run_id,
            user_message="parallel public news fetch and report",
            context_messages=[],
            memory_context=None,
        ).execute(plan)

        task_run = (await db.execute(select(AgentTaskRun).where(AgentTaskRun.run_id == run_id))).scalar_one()
        logs = list(
            (
                await db.execute(
                    select(AgentWorkerRunLog)
                    .where(AgentWorkerRunLog.task_run_id == task_run.id)
                    .order_by(AgentWorkerRunLog.id.asc())
                )
            ).scalars().all()
        )

        print(
            {
                "runId": run_id,
                "resultStatus": result.status,
                "taskRunStatus": task_run.status,
                "workerLogCount": len(logs),
                "workerWindows": [
                    {
                        "workerRunId": row.worker_run_id,
                        "workerType": row.worker_type,
                        "startedAt": row.started_at.isoformat() if row.started_at else None,
                        "finishedAt": row.finished_at.isoformat() if row.finished_at else None,
                        "status": row.status,
                    }
                    for row in logs
                ],
            }
        )
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
