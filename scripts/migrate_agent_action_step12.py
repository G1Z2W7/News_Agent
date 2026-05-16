import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config.db_conf import engine
from models.base import Base
from models.agent_tool_call_log import AgentToolCallLog  # noqa: F401


ALTER_STATEMENTS = [
    "ALTER TABLE agent_pending_action ADD COLUMN executing_at DATETIME NULL",
    "ALTER TABLE agent_pending_action ADD COLUMN failed_at DATETIME NULL",
    "ALTER TABLE agent_pending_action ADD COLUMN error_message TEXT NULL COMMENT '执行失败错误信息'",
    "ALTER TABLE agent_pending_action ADD COLUMN execution_result_json TEXT NULL COMMENT '执行结果JSON快照'",
]


async def migrate():
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            for statement in ALTER_STATEMENTS:
                try:
                    await conn.execute(text(statement))
                except Exception as exc:
                    message = str(exc).lower()
                    if "duplicate column" in message or "1060" in message:
                        continue
                    raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(migrate())
