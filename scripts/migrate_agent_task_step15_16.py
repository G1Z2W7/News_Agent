from pathlib import Path
import sys

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.db_conf import engine  # noqa: E402
from models.base import Base  # noqa: E402
from models.agent_task_run import AgentTaskRun  # noqa: F401,E402
from models.agent_task_node import AgentTaskNode  # noqa: F401,E402
from models.agent_task_artifact import AgentTaskArtifact  # noqa: F401,E402
from models.agent_task_replan_log import AgentTaskReplanLog  # noqa: F401,E402
from models.agent_worker_run_log import AgentWorkerRunLog  # noqa: F401,E402


async def ensure_column(conn, table_name: str, column_name: str, ddl: str):
    result = await conn.execute(text(f"SHOW COLUMNS FROM `{table_name}` LIKE :column_name"), {"column_name": column_name})
    row = result.first()
    if row:
        print(f"[skip] {table_name}.{column_name} already exists")
        return
    await conn.execute(text(f"ALTER TABLE `{table_name}` ADD COLUMN {ddl}"))
    print(f"[ok] added {table_name}.{column_name}")


async def main():
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

            for column_name, ddl in [
                ("last_observation_json", "`last_observation_json` text NULL COMMENT 'Last observation JSON' AFTER `final_result_json`"),
                ("supervisor_state_json", "`supervisor_state_json` text NULL COMMENT 'Supervisor state JSON' AFTER `last_observation_json`"),
                ("degraded_reason", "`degraded_reason` text NULL COMMENT 'Degraded delivery reason' AFTER `supervisor_state_json`"),
                ("replan_count", "`replan_count` int UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Replan count' AFTER `degraded_reason`"),
                ("active_worker_count", "`active_worker_count` int UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Active worker count' AFTER `replan_count`"),
            ]:
                await ensure_column(conn, "agent_task_run", column_name, ddl)

            for column_name, ddl in [
                ("superseded_by_node_id", "`superseded_by_node_id` int UNSIGNED NULL COMMENT 'Replacement node id' AFTER `parent_node_id`"),
                ("dispatch_status", "`dispatch_status` varchar(30) NOT NULL DEFAULT 'queued' COMMENT 'queued/dispatched/completed/failed' AFTER `status`"),
                ("worker_type", "`worker_type` varchar(50) NULL COMMENT 'Worker type' AFTER `assigned_worker`"),
                ("worker_run_id", "`worker_run_id` varchar(32) NULL COMMENT 'Worker run id' AFTER `worker_type`"),
                ("observation_json", "`observation_json` text NULL COMMENT 'Observation JSON' AFTER `output_json`"),
                ("failure_type", "`failure_type` varchar(30) NULL COMMENT 'retryable/replaceable/degradable/fatal' AFTER `retry_count`"),
            ]:
                await ensure_column(conn, "agent_task_node", column_name, ddl)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
