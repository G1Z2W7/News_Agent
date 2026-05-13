from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools.base import BaseAgentTool
from crud.favorite import add_news_favorite, remove_news_favorite


class FavoriteAddTool(BaseAgentTool):
    name = "favorite.add"
    description = "Add a news article to the current user's favorites."
    read_only = False
    requires_confirmation = True
    confirmation_template = "是否确认收藏新闻 ID {newsId}？"
    parameters_schema = {
        "type": "object",
        "properties": {
            "newsId": {
                "type": "integer",
                "description": "The target news id to add to favorites.",
            }
        },
        "required": ["newsId"],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        news_id = int(arguments["newsId"])
        favorite, created = await add_news_favorite(
            db=self.db,
            user_id=self.current_user.id,
            news_id=news_id,
        )
        return {
            "newsId": news_id,
            "created": created,
            "favoriteId": favorite.id,
        }


class FavoriteRemoveTool(BaseAgentTool):
    name = "favorite.remove"
    description = "Remove a news article from the current user's favorites."
    read_only = False
    requires_confirmation = True
    confirmation_template = "是否确认取消收藏新闻 ID {newsId}？"
    parameters_schema = {
        "type": "object",
        "properties": {
            "newsId": {
                "type": "integer",
                "description": "The target news id to remove from favorites.",
            }
        },
        "required": ["newsId"],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        news_id = int(arguments["newsId"])
        deleted = await remove_news_favorite(
            db=self.db,
            user_id=self.current_user.id,
            news_id=news_id,
        )
        return {
            "newsId": news_id,
            "deleted": deleted,
        }
