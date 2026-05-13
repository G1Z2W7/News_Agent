"""
负责根据当前登录用户的：

- 收藏
- 历史
- 搜索历史

构建长期偏好画像文本。

"""

from collections import Counter

from crud.favorite import get_favorite_list
from crud.history import get_history_list
from crud.search_history import get_search_history
from crud.news_cache import get_categories
from utils.config_utils import (
    AGENT_MEMORY_MAX_FAVORITE_ITEMS,
    AGENT_MEMORY_MAX_HISTORY_ITEMS,
    AGENT_MEMORY_MAX_SEARCH_ITEMS,
)


class UserProfileMemoryBuilder:
    def __init__(self, db, current_user):
        self.db = db
        self.current_user = current_user

    async def build_profile_text(self) -> str:
        if not self.current_user:
            return ""

        category_rows = await get_categories(self.db, skip=0, limit=100)
        category_map = {
            item["id"]: item["name"]
            for item in (category_rows or [])
            if isinstance(item, dict)
        }

        favorite_rows, _favorite_total = await get_favorite_list(
            db=self.db,
            user_id=self.current_user.id,
            page=1,
            page_size=AGENT_MEMORY_MAX_FAVORITE_ITEMS,
        )
        history_rows, _history_total = await get_history_list(
            db=self.db,
            user_id=self.current_user.id,
            page=1,
            page_size=AGENT_MEMORY_MAX_HISTORY_ITEMS,
        )
        search_rows = await get_search_history(
            db=self.db,
            user_id=self.current_user.id,
            limit=AGENT_MEMORY_MAX_SEARCH_ITEMS,
        )

        favorite_categories = [
            category_map.get(news.category_id, f"category_{news.category_id}")
            for news, _favorite_time, _favorite_id in favorite_rows
        ]
        history_categories = [
            category_map.get(news.category_id, f"category_{news.category_id}")
            for news, _view_time, _history_id in history_rows
        ]
        search_keywords = [item.keyword for item in search_rows]

        favorite_counter = Counter(favorite_categories)
        history_counter = Counter(history_categories)

        lines = []
        lines.append(f"Current user: {self.current_user.username}")

        if favorite_counter:
            top_favorites = ", ".join(
                f"{name}({count})"
                for name, count in favorite_counter.most_common(3)
            )
            lines.append(f"Top favorite categories: {top_favorites}")

        if history_counter:
            top_history = ", ".join(
                f"{name}({count})"
                for name, count in history_counter.most_common(3)
            )
            lines.append(f"Top browsing categories: {top_history}")

        if search_keywords:
            lines.append("Recent search keywords: " + ", ".join(search_keywords[:5]))

        return "\n".join(lines).strip()