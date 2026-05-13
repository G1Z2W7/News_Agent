from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools.base import BaseAgentTool
from crud.history import get_history_list
from schemas.base import NewsItemBase


class HistoryListTool(BaseAgentTool):
    name = "history.list"
    description = "Get the current user's browsing history list."
    parameters_schema = {
        "type": "object",
        "properties": {
            "page": {
                "type": "integer",
                "default": 1,
            },
            "pageSize": {
                "type": "integer",
                "default": 5,
            },
        },
        "required": [],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        page = int(arguments.get("page", 1) or 1)
        page_size = int(arguments.get("pageSize", 5) or 5)

        if page < 1:
            page = 1
        if page_size < 1:
            page_size = 5
        if page_size > 10:
            page_size = 10

        rows, total = await get_history_list(
            db=self.db,
            user_id=self.current_user.id,
            page=page,
            page_size=page_size,
        )

        history_list = [
            {
                **NewsItemBase.model_validate(news).model_dump(mode="json", by_alias=False),
                "viewTime": view_time,
                "historyId": history_id,
            }
            for news, view_time, history_id in rows
        ]

        return {
            "list": history_list,
            "total": total,
            "page": page,
            "pageSize": page_size,
        }
