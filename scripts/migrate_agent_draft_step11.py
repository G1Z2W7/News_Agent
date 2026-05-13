import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config.db_conf import engine


ALTER_STATEMENTS = [
    "ALTER TABLE agent_draft ADD COLUMN source_news_id INT UNSIGNED NULL COMMENT 'Source published news id when editing existing content'",
    "ALTER TABLE agent_draft ADD COLUMN source_news_title VARCHAR(255) NULL COMMENT 'Source published news title when editing existing content'",
]


async def migrate():
    try:
        async with engine.begin() as conn:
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
