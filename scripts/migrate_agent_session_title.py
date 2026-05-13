import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config.db_conf import engine


async def migrate():
    try:
        async with engine.begin() as conn:
            result = await conn.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = DATABASE()
                      AND TABLE_NAME = 'agent_session'
                      AND COLUMN_NAME = 'title'
                    """
                )
            )
            has_title = result.scalar_one() > 0

            if not has_title:
                await conn.execute(
                    text(
                        """
                        ALTER TABLE agent_session
                        ADD COLUMN title VARCHAR(100) NOT NULL DEFAULT '新会话' COMMENT '会话标题'
                        AFTER user_id
                        """
                    )
                )

            result = await conn.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM INFORMATION_SCHEMA.STATISTICS
                    WHERE TABLE_SCHEMA = DATABASE()
                      AND TABLE_NAME = 'agent_session'
                      AND INDEX_NAME = 'idx_agent_session_updated_at'
                    """
                )
            )
            has_index = result.scalar_one() > 0

            if not has_index:
                await conn.execute(
                    text(
                        """
                        CREATE INDEX idx_agent_session_updated_at
                        ON agent_session (updated_at)
                        """
                    )
                )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(migrate())
