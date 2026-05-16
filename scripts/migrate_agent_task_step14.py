from pathlib import Path
import sys

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.db_conf import engine  # noqa: E402


async def ensure_column(conn, table_name: str, column_name: str, ddl: str):
    result = await conn.execute(text(f"SHOW COLUMNS FROM `{table_name}` LIKE :column_name"), {"column_name": column_name})
    row = result.first()
    if row:
        print(f"[skip] {table_name}.{column_name} already exists")
        return
    await conn.execute(text(f"ALTER TABLE `{table_name}` ADD COLUMN {ddl}"))
    print(f"[ok] added {table_name}.{column_name}")


async def main():
    async with engine.begin() as conn:
        await ensure_column(
            conn,
            "agent_task_node",
            "strategy",
            "`strategy` varchar(50) NULL COMMENT '通用任务原语策略' AFTER `node_type`",
        )
        await ensure_column(
            conn,
            "agent_task_node",
            "artifact_refs_json",
            "`artifact_refs_json` text NULL COMMENT 'artifact引用JSON' AFTER `expected_output`",
        )
        await ensure_column(
            conn,
            "agent_task_node",
            "retry_policy_json",
            "`retry_policy_json` text NULL COMMENT '重试策略JSON' AFTER `artifact_refs_json`",
        )


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
