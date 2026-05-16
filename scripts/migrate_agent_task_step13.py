from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.db_conf import engine  # noqa: E402
from models.base import Base  # noqa: E402
from models.agent_task_run import AgentTaskRun  # noqa: F401,E402
from models.agent_task_node import AgentTaskNode  # noqa: F401,E402
from models.agent_task_artifact import AgentTaskArtifact  # noqa: F401,E402


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
