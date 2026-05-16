from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools.base import BaseAgentTool
from crud.news_cache import (
    category_exists,
    get_all_news_count,
    get_all_news_list,
    get_news_search,
    get_news_detail_byId,
    get_related_news,
    get_categories,
)


class NewsListTool(BaseAgentTool):
    name = "news.list"
    description = (
        "List public news articles. Use this for latest public news, a specific public category, "
        "or public news filtered by keyword. Do not use this for the current user's own published news."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "keyword": {
                "type": "string",
                "description": "Optional keyword filter for public news.",
            },
            "categoryId": {
                "type": "integer",
                "description": "Optional public news category id. Use after resolving category names.",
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
        "required": [],
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, arguments: dict[str, Any]) -> Any:
        keyword = (arguments.get("keyword") or "").strip() or None
        category_id = arguments.get("categoryId")
        if category_id is not None:
            category_id = int(category_id)
            if not await category_exists(self.db, category_id):
                raise ValueError("category not found")

        page = max(int(arguments.get("page", 1) or 1), 1)
        page_size = max(1, min(int(arguments.get("pageSize", 5) or 5), 20))
        sort = arguments.get("sort", "latest") or "latest"
        if sort not in {"latest", "views"}:
            sort = "latest"

        skip = (page - 1) * page_size

        if keyword or category_id is not None:
            result_list, total = await get_news_search(
                db=self.db,
                keyword=keyword,
                skip=skip,
                limit=page_size,
                category_id=category_id,
                sort=sort,
            )
        else:
            result_list = await get_all_news_list(
                db=self.db,
                skip=skip,
                limit=page_size,
                sort=sort,
            )
            total = await get_all_news_count(self.db)

        return {
            "list": result_list,
            "total": total,
            "page": page,
            "pageSize": page_size,
            "sort": sort,
            "hasMore": skip + len(result_list) < total,
            "categoryId": category_id,
            "keyword": keyword,
        }


class NewsSearchTool(BaseAgentTool):
    name = "news.search"
    description = (
        "Search public news articles by explicit keyword. Use this when the user gives a concrete search term. "
        "For latest public news or category browsing, prefer news.list."
    )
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
    description = (
        "Get a public news article detail by its id. The result also includes related public news "
        "from the same category."
    )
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


class NewsBatchGetDetailTool(BaseAgentTool):
    name = "news.batch_get_detail"
    description = (
        "Get details for multiple public news articles at once. Use this when the user asks to read, summarize, "
        "or compare several public news items together."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "newsIds": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "A list of public news ids. Recommended length is 2 to 10.",
            },
        },
        "required": ["newsIds"],
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, arguments: dict[str, Any]) -> Any:
        raw_ids = arguments.get("newsIds") or []
        if not isinstance(raw_ids, list):
            raise ValueError("newsIds must be a list")

        normalized_ids: list[int] = []
        for item in raw_ids[:10]:
            normalized_ids.append(int(item))

        if not normalized_ids:
            raise ValueError("newsIds cannot be empty")

        details: list[dict[str, Any]] = []
        missing_ids: list[int] = []

        for news_id in normalized_ids:
            news_detail = await get_news_detail_byId(self.db, news_id)
            if not news_detail:
                missing_ids.append(news_id)
                continue
            details.append(
                {
                    "id": news_detail.id,
                    "title": news_detail.title,
                    "description": news_detail.description,
                    "content": news_detail.content,
                    "image": news_detail.image,
                    "author": news_detail.author,
                    "categoryId": news_detail.category_id,
                    "views": news_detail.views,
                    "publishTime": news_detail.publish_time,
                }
            )

        return {
            "list": details,
            "total": len(details),
            "missingIds": missing_ids,
        }


class NewsGetCategoriesTool(BaseAgentTool):
    name = "news.get_categories"
    description = "Get public news categories. Use this to resolve category names before calling news.list."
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
