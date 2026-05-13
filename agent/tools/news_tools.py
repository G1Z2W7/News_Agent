from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools.base import BaseAgentTool
from crud.news_cache import (
    get_news_search,
    get_news_detail_byId,
    get_related_news,
    get_categories,
)


class NewsSearchTool(BaseAgentTool):
    name = "news.search"
    description = "Search public news articles by keyword."
    parameters_schema = {
        "type": "object",
        "properties": {
            "keyword": {
                "type": "string",
                "description": "Search keyword such as AI, tech, chips, GPU, or large models.",
            },
            "page": {
                "type": "integer",
                "description": "Page number, starting from 1.",
                "default": 1,
            },
            "pageSize": {
                "type": "integer",
                "description": "Page size, recommended between 3 and 10.",
                "default": 5,
            },
            "sort": {
                "type": "string",
                "enum": ["latest", "views"],
                "description": "Sort by latest or popularity.",
                "default": "latest",
            },
        },
        "required": ["keyword"],
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, arguments: dict[str, Any]) -> Any:
        keyword = (arguments.get("keyword") or "").strip()
        if not keyword:
            raise ValueError("keyword cannot be empty")

        page = int(arguments.get("page", 1) or 1)
        page_size = int(arguments.get("pageSize", 5) or 5)
        sort = arguments.get("sort", "latest") or "latest"

        if page < 1:
            page = 1
        if page_size < 1:
            page_size = 5
        if page_size > 10:
            page_size = 10
        if sort not in {"latest", "views"}:
            sort = "latest"

        skip = (page - 1) * page_size

        result_list, total = await get_news_search(
            db=self.db,
            keyword=keyword,
            skip=skip,
            limit=page_size,
            category_id=None,
            sort=sort,
        )

        return {
            "list": result_list,
            "total": total,
            "page": page,
            "pageSize": page_size,
            "sort": sort,
        }


class NewsGetDetailTool(BaseAgentTool):
    name = "news.get_detail"
    description = "Get a public news article detail by its id."
    parameters_schema = {
        "type": "object",
        "properties": {
            "newsId": {
                "type": "integer",
                "description": "The target news id.",
            }
        },
        "required": ["newsId"],
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, arguments: dict[str, Any]) -> Any:
        news_id = int(arguments.get("newsId"))
        news_detail = await get_news_detail_byId(self.db, news_id)
        if not news_detail:
            raise ValueError("news not found")

        related_news = await get_related_news(
            self.db,
            news_id=news_detail.id,
            category_id=news_detail.category_id,
        )

        return {
            "id": news_detail.id,
            "title": news_detail.title,
            "description": news_detail.description,
            "content": news_detail.content,
            "image": news_detail.image,
            "author": news_detail.author,
            "categoryId": news_detail.category_id,
            "views": news_detail.views,
            "publishTime": news_detail.publish_time,
            "relatedNews": related_news,
        }


class NewsGetCategoriesTool(BaseAgentTool):
    name = "news.get_categories"
    description = "Get public news categories."
    parameters_schema = {
        "type": "object",
        "properties": {},
        "required": [],
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, arguments: dict[str, Any]) -> Any:
        categories = await get_categories(self.db, skip=0, limit=100)
        return {
            "list": categories or [],
            "total": len(categories or []),
        }