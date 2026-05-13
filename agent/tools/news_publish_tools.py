from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from cache.news_cache import (
    clear_cache_all_news_list,
    clear_cache_news_list,
    clear_cache_news_search_list,
    clear_cache_news_search_suggest,
)
from crud.news_cache import create_news_by_user
from agent.runtime.agent_draft_service import AgentDraftService
from agent.tools.base import BaseAgentTool
from schemas.news import NewsCreateRequest


class NewsPublishTool(BaseAgentTool):
    name = "news.publish"
    description = "Publish the current user's news draft."
    read_only = False
    requires_confirmation = True
    confirmation_template = "是否确认发布新闻《{title}》到分类 ID {categoryId}？"
    parameters_schema = {
        "type": "object",
        "properties": {
            "draftId": {"type": "string"},
            "draftVersion": {"type": "integer"},
            "title": {"type": "string"},
            "description": {"type": "string"},
            "content": {"type": "string"},
            "image": {"type": "string"},
            "categoryId": {"type": "integer"},
        },
        "required": ["draftId", "draftVersion", "title", "content", "categoryId"],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user
        self.draft_service = AgentDraftService()

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        draft_id = (arguments.get("draftId") or "").strip()
        draft_version = int(arguments.get("draftVersion") or 0)
        if not draft_id:
            raise ValueError("draftId is required")

        draft = await self.draft_service.get_user_draft_by_draft_id(
            current_user=self.current_user,
            draft_id=draft_id,
        )
        if not draft:
            raise ValueError("draft not found")
        if int(draft.version or 0) != draft_version:
            raise ValueError("draft version has changed, please confirm again")

        news_data = NewsCreateRequest(
            title=arguments["title"],
            description=arguments.get("description"),
            content=arguments["content"],
            image=arguments.get("image"),
            categoryId=int(arguments["categoryId"]),
        )
        try:
            news = await create_news_by_user(self.db, self.current_user, news_data)
        except HTTPException as exc:
            raise ValueError(exc.detail) from exc
        await clear_cache_news_list()
        await clear_cache_all_news_list()
        await clear_cache_news_search_suggest()
        await clear_cache_news_search_list()

        return {
            "draftId": draft_id,
            "draftVersion": draft_version,
            "newsId": news.id,
            "title": news.title,
            "categoryId": news.category_id,
            "publishedTime": news.publish_time,
        }
