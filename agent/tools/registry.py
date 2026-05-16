from agent.tools.draft_tools import DraftClearTool, DraftGetCurrentTool, DraftUpdateTool
from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools.favorite_tools import FavoriteListTool
from agent.tools.favorite_write_tools import FavoriteAddTool, FavoriteRemoveTool
from agent.tools.history_tools import HistoryListTool
from agent.tools.history_write_tools import HistoryClearTool
from agent.tools.news_tools import (
    NewsGetCategoriesTool,
    NewsBatchGetDetailTool,
    NewsGetDetailTool,
    NewsListTool,
    NewsSearchTool,
)
from agent.tools.news_publish_tools import NewsPublishTool
from agent.tools.news_manage_tools import (
    NewsDeleteMyNewsTool,
    NewsMyDetailTool,
    NewsMyListTool,
    NewsUpdateMyNewsTool,
)


class ToolRegistry:
    def __init__(self, db: AsyncSession, current_user=None, session_id: str | None = None):
        self.db = db
        self.current_user = current_user
        self.session_id = session_id
        self.tools: dict[str, object] = {}

        self._register_public_tools()
        self._register_user_tools()

    def _register_public_tools(self):
        self.tools["news.list"] = NewsListTool(self.db)
        self.tools["news.search"] = NewsSearchTool(self.db)
        self.tools["news.get_detail"] = NewsGetDetailTool(self.db)
        self.tools["news.batch_get_detail"] = NewsBatchGetDetailTool(self.db)
        self.tools["news.get_categories"] = NewsGetCategoriesTool(self.db)

    def _register_user_tools(self):
        if not self.current_user:
            return

        self.tools["draft.get_current"] = DraftGetCurrentTool(
            current_user=self.current_user,
            session_id=self.session_id,
        )
        self.tools["draft.update"] = DraftUpdateTool(
            current_user=self.current_user,
            session_id=self.session_id,
        )
        self.tools["draft.clear"] = DraftClearTool(
            current_user=self.current_user,
            session_id=self.session_id,
        )
        self.tools["favorite.list"] = FavoriteListTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["news.my_list"] = NewsMyListTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["news.my_detail"] = NewsMyDetailTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["history.list"] = HistoryListTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["favorite.add"] = FavoriteAddTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["favorite.remove"] = FavoriteRemoveTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["history.clear"] = HistoryClearTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["news.publish"] = NewsPublishTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["news.update_my_news"] = NewsUpdateMyNewsTool(
            db=self.db,
            current_user=self.current_user,
        )
        self.tools["news.delete_my_news"] = NewsDeleteMyNewsTool(
            db=self.db,
            current_user=self.current_user,
        )

    def get_tool(self, tool_name: str):
        return self.tools.get(tool_name)

    def get_openai_tools(self) -> list[dict]:
        return [tool.to_openai_tool() for tool in self.tools.values()]

    def get_langchain_tools(self) -> list[object]:
        return [tool.to_langchain_tool() for tool in self.tools.values()]
