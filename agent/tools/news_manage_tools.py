from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from cache.news_cache import (
    clear_cache_all_news_list,
    clear_cache_news_list,
    clear_cache_news_search_list,
    clear_cache_news_search_suggest,
)
from crud.news_cache import (
    get_user_news_detail,
    get_user_news_list,
    soft_delete_user_news,
    update_user_news,
)
from agent.runtime.agent_draft_service import AgentDraftService
from agent.tools.base import BaseAgentTool
from schemas.base import NewsItemBase
from schemas.news import NewsUpdateRequest, UserNewsDetailResponse


class NewsMyListTool(BaseAgentTool):
    name = "news.my_list"
    description = (
        "List only the current user's own published news articles. "
        "Never use this for public news browsing or public category queries."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "page": {"type": "integer", "default": 1},
            "pageSize": {"type": "integer", "default": 5},
            "keyword": {"type": "string"},
            "categoryId": {"type": "integer"},
        },
        "required": [],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        page = max(int(arguments.get("page", 1) or 1), 1)
        page_size = int(arguments.get("pageSize", 5) or 5)
        page_size = max(1, min(page_size, 20))
        skip = (page - 1) * page_size
        keyword = (arguments.get("keyword") or "").strip() or None
        category_id = arguments.get("categoryId")
        if category_id is not None:
            category_id = int(category_id)

        items, total = await get_user_news_list(
            db=self.db,
            user_id=self.current_user.id,
            skip=skip,
            limit=page_size,
            category_id=category_id,
            keyword=keyword,
        )
        result_list = [
            NewsItemBase.model_validate(item).model_dump(mode="json", by_alias=True)
            for item in items
        ]
        return {
            "list": result_list,
            "total": total,
            "page": page,
            "pageSize": page_size,
            "hasMore": skip + len(result_list) < total,
        }


class NewsMyDetailTool(BaseAgentTool):
    name = "news.my_detail"
    description = (
        "Get detail of one published news article owned by the current user only. "
        "Never use this for public news."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "newsId": {"type": "integer"},
        },
        "required": ["newsId"],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        news_id = int(arguments.get("newsId"))
        news_item = await get_user_news_detail(self.db, self.current_user.id, news_id)
        if not news_item:
            raise ValueError("published news not found")

        return UserNewsDetailResponse.model_validate(news_item).model_dump(
            mode="json",
            by_alias=True,
        )


class NewsUpdateMyNewsTool(BaseAgentTool):
    name = "news.update_my_news"
    description = "Update one published news article owned by the current user."
    read_only = False
    requires_confirmation = True
    confirmation_template = "是否确认更新新闻《{title}》？"
    parameters_schema = {
        "type": "object",
        "properties": {
            "draftId": {"type": "string"},
            "draftVersion": {"type": "integer"},
            "newsId": {"type": "integer"},
            "title": {"type": "string"},
            "description": {"type": "string"},
            "content": {"type": "string"},
            "image": {"type": "string"},
            "categoryId": {"type": "integer"},
            "sourceNewsTitle": {"type": "string"},
        },
        "required": ["draftId", "draftVersion", "newsId", "title", "content", "categoryId"],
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
        news_id = int(arguments.get("newsId") or 0)
        if not draft_id:
            raise ValueError("draftId is required")
        if news_id <= 0:
            raise ValueError("newsId is required")

        draft = await self.draft_service.get_user_draft_by_draft_id(
            current_user=self.current_user,
            draft_id=draft_id,
        )
        if not draft:
            raise ValueError("draft not found")
        if int(draft.version or 0) != draft_version:
            raise ValueError("draft version has changed, please confirm again")

        news_data = NewsUpdateRequest(
            title=arguments["title"],
            description=arguments.get("description"),
            content=arguments["content"],
            image=arguments.get("image"),
            categoryId=int(arguments["categoryId"]),
        )
        try:
            updated_news = await update_user_news(
                db=self.db,
                user=self.current_user,
                news_id=news_id,
                news_data=news_data,
            )
        except HTTPException as exc:
            raise ValueError(exc.detail) from exc
        if not updated_news:
            raise ValueError("published news not found")

        await clear_cache_news_list()
        await clear_cache_all_news_list()
        await clear_cache_news_search_suggest()
        await clear_cache_news_search_list()

        return {
            "draftId": draft_id,
            "draftVersion": draft_version,
            "newsId": updated_news.id,
            "title": updated_news.title,
            "categoryId": updated_news.category_id,
            "updatedTime": updated_news.updated_at,
        }


class NewsDeleteMyNewsTool(BaseAgentTool):
    name = "news.delete_my_news"
    description = "Delete one published news article owned by the current user."
    read_only = False
    requires_confirmation = True
    confirmation_template = "是否确认删除新闻《{title}》？"
    parameters_schema = {
        "type": "object",
        "properties": {
            "newsId": {"type": "integer"},
            "title": {"type": "string"},
        },
        "required": ["newsId"],
    }

    def __init__(self, db: AsyncSession, current_user):
        self.db = db
        self.current_user = current_user

    async def execute(self, arguments: dict[str, Any]) -> Any:
        if not self.current_user:
            raise ValueError("current user is required")

        news_id = int(arguments.get("newsId") or 0)
        if news_id <= 0:
            raise ValueError("newsId is required")

        existing = await get_user_news_detail(self.db, self.current_user.id, news_id)
        if not existing:
            raise ValueError("published news not found")

        deleted = await soft_delete_user_news(self.db, self.current_user.id, news_id)
        if not deleted:
            raise ValueError("delete failed")

        await clear_cache_news_list()
        await clear_cache_all_news_list()
        await clear_cache_news_search_suggest()
        await clear_cache_news_search_list()

        return {
            "newsId": news_id,
            "title": existing.title,
            "deleted": True,
        }
