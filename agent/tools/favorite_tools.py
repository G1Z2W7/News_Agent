from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools.base import BaseAgentTool
from crud.favorite import get_favorite_list
from schemas.base import NewsItemBase


class FavoriteListTool(BaseAgentTool):
    name = "favorite.list"
    description = "Get the current user's favorite news list."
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

        rows, total = await get_favorite_list(
            db=self.db,
            user_id=self.current_user.id,
            page=page,
            page_size=page_size,
        )

        favorite_list = [
            {
                **NewsItemBase.model_validate(news).model_dump(mode="json", by_alias=False),
                "favoriteTime": favorite_time,
                "favoriteId": favorite_id,
            }
            for news, favorite_time, favorite_id in rows
        ]

        return {
            "list": favorite_list,
            "total": total,
            "page": page,
            "pageSize": page_size,
        }
