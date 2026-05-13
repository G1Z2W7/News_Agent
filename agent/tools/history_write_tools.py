from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools.base import BaseAgentTool
from crud.history import delete_all_history


class HistoryClearTool(BaseAgentTool):
    name = "history.clear"
    description = "Clear the current user's browsing history."
    read_only = False
    requires_confirmation = True
    confirmation_template = "是否确认清空你的全部浏览历史？"
    parameters_schema = {
        "type": "object",
        "properties": {},
        "required": [],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        deleted_count = await delete_all_history(
            db=self.db,
            user_id=self.current_user.id,
        )
        return {
            "deletedCount": deleted_count,
        }
