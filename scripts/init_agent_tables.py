import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
import asyncio

from config.db_conf import engine
from models.base import Base

# 导入模型，确保 metadata 收集到表定义
from models.agent_session import AgentSession, AgentMessage  # noqa: F401


async def init_tables():
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(init_tables())
