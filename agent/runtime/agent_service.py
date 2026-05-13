import logging
import re

from config.db_conf import AsyncSessionLocal
from crud.news_cache import get_categories, get_user_news_detail, get_user_news_list
from agent.llm.factory import build_llm_provider
from agent.memory.context_memory import ContextMemoryManager
from agent.memory.manager import AgentMemoryManager
from agent.runtime.agent_action_service import AgentActionService
from agent.runtime.agent_draft_service import AgentDraftService
from agent.runtime.db_session_store import DatabaseSessionStore
from agent.runtime.react_runtime import ReActRunResult, ReActRuntime
from agent.runtime.session_store import InMemorySessionStore
from agent.schemas.chat import AgentChatDebug, AgentChatResponse, AgentToolCallDebug
from agent.tools.registry import ToolRegistry
from models.users import User
from utils.config_utils import AGENT_MAX_CONTEXT_MESSAGES, AGENT_SESSION_STORE_BACKEND

logger = logging.getLogger(__name__)


ZH_LOGIN_REQUIRED = "\u8bf7\u5148\u767b\u5f55\u540e\u518d\u4f7f\u7528\u65b0\u95fb\u667a\u80fd\u52a9\u624b\u3002"
ZH_DRAFT_CLEARED = "\u5df2\u6e05\u7a7a\u5f53\u524d\u8349\u7a3f\u3002"
ZH_DRAFT_EMPTY = "\u5f53\u524d\u6ca1\u6709\u53ef\u6e05\u7a7a\u7684\u8349\u7a3f\u3002"
ZH_PUBLISH_NO_DRAFT = "\u5f53\u524d\u6ca1\u6709\u53ef\u53d1\u5e03\u7684\u8349\u7a3f\uff0c\u8bf7\u5148\u8ba9\u6211\u5e2e\u4f60\u751f\u6210\u6216\u6574\u7406\u4e00\u7bc7\u65b0\u95fb\u8349\u7a3f\u3002"
ZH_UPDATE_NO_DRAFT = "\u5f53\u524d\u6ca1\u6709\u53ef\u66f4\u65b0\u7684\u8349\u7a3f\uff0c\u8bf7\u5148\u52a0\u8f7d\u4e00\u7bc7\u5df2\u53d1\u5e03\u65b0\u95fb\u518d\u4fee\u6539\u3002"
ZH_DELETE_TARGET_UNKNOWN = "\u5f53\u524d\u65e0\u6cd5\u786e\u5b9a\u4f60\u8981\u5220\u9664\u54ea\u7bc7\u5df2\u53d1\u5e03\u65b0\u95fb\uff0c\u8bf7\u660e\u786e newsId \u6216\u5148\u6253\u5f00\u76ee\u6807\u65b0\u95fb\u3002"


class AgentService:
    def __init__(self):
        self.memory_manager = ContextMemoryManager(max_messages=AGENT_MAX_CONTEXT_MESSAGES)
        self.llm_provider = build_llm_provider()
        self.agent_memory_manager = AgentMemoryManager(llm_provider=self.llm_provider)
        self.agent_action_service = AgentActionService()
        self.agent_draft_service = AgentDraftService()

    def _build_session_store(self, db):
        if AGENT_SESSION_STORE_BACKEND == "memory":
            return InMemorySessionStore()
        return DatabaseSessionStore(db)

    def build_login_required_response(self, session_id: str | None = None) -> AgentChatResponse:
        return AgentChatResponse(
            sessionId=session_id or "",
            reply=ZH_LOGIN_REQUIRED,
            historyCount=0,
            requiresConfirmation=False,
            pendingAction=None,
            draft=None,
            draftUpdated=False,
            debug=AgentChatDebug(
                provider="guard",
                intent="login_required",
                toolCalls=[],
                steps=0,
                sessionSummaryUsed=False,
                userProfileUsed=False,
            ),
        )

    def _extract_news_id(self, message: str) -> int | None:
        patterns = [
            r"newsid\s*[:=]?\s*(\d+)",
            r"news\s+id\s*[:=]?\s*(\d+)",
            r"\u65b0\u95fbid\u4e3a?\s*(\d+)",
            r"\u65b0\u95fbid\s*(\d+)",
            r"id\u4e3a\s*(\d+)\s*\u7684\u65b0\u95fb",
        ]
        for pattern in patterns:
            match = re.search(pattern, message, flags=re.IGNORECASE)
            if match:
                return int(match.group(1))
        return None

    def _build_direct_pending_candidate(self, message: str, tool_registry) -> dict | None:
        lower_message = message.lower()
        news_id = self._extract_news_id(message)

        remove_keywords = ["favorite.remove", "\u53d6\u6d88\u6536\u85cf", "remove favorite", "unfavorite"]
        add_keywords = ["favorite.add", "\u5e2e\u6211\u6536\u85cf", "\u6536\u85cf\u65b0\u95fb", "add favorite", "favorite news"]
        clear_history_keywords = ["history.clear", "\u6e05\u7a7a\u6d4f\u89c8\u5386\u53f2", "clear history"]

        if any(keyword in lower_message for keyword in [item.lower() for item in clear_history_keywords]):
            tool = tool_registry.get_tool("history.clear")
            if tool:
                return {
                    "toolName": "history.clear",
                    "arguments": {},
                    "confirmationMessage": tool.build_confirmation_message({}),
                }

        if news_id is not None and any(keyword in lower_message for keyword in [item.lower() for item in remove_keywords]):
            tool = tool_registry.get_tool("favorite.remove")
            if tool:
                arguments = {"newsId": news_id}
                return {
                    "toolName": "favorite.remove",
                    "arguments": arguments,
                    "confirmationMessage": tool.build_confirmation_message(arguments),
                }

        if news_id is not None and any(keyword in lower_message for keyword in [item.lower() for item in add_keywords]):
            tool = tool_registry.get_tool("favorite.add")
            if tool:
                arguments = {"newsId": news_id}
                return {
                    "toolName": "favorite.add",
                    "arguments": arguments,
                    "confirmationMessage": tool.build_confirmation_message(arguments),
                }

        return None

    def _is_publish_intent(self, message: str) -> bool:
        patterns = [
            "\u73b0\u5728\u53d1\u5e03",
            "\u7acb\u5373\u53d1\u5e03",
            "\u5e2e\u6211\u53d1\u5e03",
            "\u53d1\u5e03\u8fd9\u7bc7",
            "\u628a\u8fd9\u7bc7\u53d1\u5e03",
            "\u53d1\u51fa\u53bb",
            "publish",
        ]
        lower_message = message.lower()
        return any(item.lower() in lower_message for item in patterns)

    def _is_update_submit_intent(self, message: str) -> bool:
        patterns = [
            "\u73b0\u5728\u66f4\u65b0",
            "\u786e\u8ba4\u66f4\u65b0",
            "\u4fdd\u5b58\u4fee\u6539",
            "\u66f4\u65b0\u8fd9\u7bc7",
            "\u63d0\u4ea4\u4fee\u6539",
            "update this",
        ]
        lower_message = message.lower()
        return any(item.lower() in lower_message for item in patterns)

    def _is_clear_draft_intent(self, message: str) -> bool:
        patterns = ["\u6e05\u7a7a\u8349\u7a3f", "\u653e\u5f03\u8349\u7a3f", "\u4e0d\u8981\u8fd9\u7bc7\u8349\u7a3f", "discard draft", "clear draft"]
        lower_message = message.lower()
        return any(item.lower() in lower_message for item in patterns)

    def _is_draft_compose_intent(self, message: str, has_current_draft: bool) -> bool:
        create_patterns = [
            "\u5e2e\u6211\u5199",
            "\u5199\u4e00\u7bc7",
            "\u751f\u6210\u4e00\u7bc7",
            "\u8d77\u8349\u4e00\u7bc7",
            "\u6574\u7406\u6210\u65b0\u95fb",
            "\u6da6\u8272\u6210\u65b0\u95fb",
            "\u751f\u6210\u8349\u7a3f",
            "\u5199\u4e2a\u8349\u7a3f",
        ]
        update_patterns = [
            "\u6807\u9898",
            "\u6458\u8981",
            "\u6b63\u6587",
            "\u5c01\u9762",
            "\u5206\u7c7b",
            "\u6539\u4e00\u4e0b",
            "\u4fee\u6539\u4e00\u4e0b",
            "\u77ed\u4e00\u70b9",
            "\u6b63\u5f0f\u4e00\u70b9",
            "\u6362\u6210",
            "\u8865\u5145",
        ]
        lower_message = message.lower()
        if any(item.lower() in lower_message for item in create_patterns):
            return True
        if has_current_draft and any(item.lower() in lower_message for item in update_patterns):
            return True
        return False

    def _should_load_published_news_into_draft(self, message: str) -> bool:
        patterns = [
            "\u4fee\u6539\u6211\u521a\u53d1\u5e03\u90a3\u7bc7",
            "\u7f16\u8f91\u6211\u521a\u53d1\u5e03\u90a3\u7bc7",
            "\u4fee\u6539\u4e0a\u4e00\u7bc7",
            "\u7f16\u8f91\u4e0a\u4e00\u7bc7",
            "\u4fee\u6539\u8fd9\u7bc7\u5df2\u53d1\u5e03",
            "\u7f16\u8f91\u8fd9\u7bc7\u5df2\u53d1\u5e03",
        ]
        lower_message = message.lower()
        if any(item.lower() in lower_message for item in patterns):
            return True
        return self._extract_news_id(message) is not None and any(
            keyword in lower_message for keyword in ["\u4fee\u6539", "\u7f16\u8f91", "\u6539", "rewrite", "edit"]
        )

    def _is_my_published_list_intent(self, message: str) -> bool:
        patterns = [
            "\u6211\u53d1\u5e03\u7684\u65b0\u95fb",
            "\u6211\u7684\u53d1\u5e03",
            "\u6211\u53d1\u8fc7\u7684\u65b0\u95fb",
            "\u5217\u51fa\u6211\u53d1\u5e03\u7684",
            "\u6211\u6700\u8fd1\u53d1\u5e03",
            "my published",
        ]
        lower_message = message.lower()
        return any(item.lower() in lower_message for item in patterns)

    def _is_my_published_detail_intent(self, message: str) -> bool:
        patterns = [
            "\u770b\u4e00\u4e0b\u6211\u521a\u53d1\u5e03\u90a3\u7bc7",
            "\u6253\u5f00\u6211\u521a\u53d1\u5e03\u90a3\u7bc7",
            "\u67e5\u770b\u4e0a\u4e00\u7bc7",
            "\u6253\u5f00\u4e0a\u4e00\u7bc7",
            "\u67e5\u770b\u6211\u53d1\u7684\u90a3\u7bc7",
            "\u770b\u6211\u4e0a\u4e00\u7bc7",
        ]
        lower_message = message.lower()
        return any(item.lower() in lower_message for item in patterns)

    def _is_delete_published_news_intent(self, message: str) -> bool:
        patterns = [
            "\u5220\u6389\u6211\u521a\u53d1\u5e03\u90a3\u7bc7",
            "\u5220\u9664\u6211\u521a\u53d1\u5e03\u90a3\u7bc7",
            "\u5220\u6389\u4e0a\u4e00\u7bc7",
            "\u5220\u9664\u4e0a\u4e00\u7bc7",
            "\u5220\u9664\u8fd9\u7bc7",
            "\u5220\u6389\u8fd9\u7bc7",
            "delete this",
        ]
        lower_message = message.lower()
        return any(item.lower() in lower_message for item in patterns)

    def _build_draft_preview_reply(self, base_reply: str, draft) -> str:
        parts = [base_reply.strip() or "\u6211\u5df2\u7ecf\u66f4\u65b0\u4e86\u5f53\u524d\u65b0\u95fb\u8349\u7a3f\u3002"]
        if getattr(draft, "source_news_title", None):
            parts.append(f"\u6765\u6e90\u6587\u7ae0\uff1a{draft.source_news_title}")
        if draft.title:
            parts.append(f"\u6807\u9898\uff1a{draft.title}")
        if draft.category_name:
            parts.append(f"\u5206\u7c7b\uff1a{draft.category_name}")
        elif draft.category_id is not None:
            parts.append(f"\u5206\u7c7bID\uff1a{draft.category_id}")
        if draft.description:
            parts.append(f"\u6458\u8981\uff1a{draft.description}")
        if draft.image:
            parts.append(f"\u5c01\u9762\u56fe\uff1a{draft.image}")
        if draft.content:
            preview = draft.content.strip()
            if len(preview) > 120:
                preview = preview[:120].rstrip() + "..."
            parts.append(f"\u6b63\u6587\u9884\u89c8\uff1a{preview}")
        if draft.missing_fields:
            parts.append("\u5f53\u524d\u8fd8\u7f3a\u5c11\u5b57\u6bb5\uff1a" + "\u3001".join(draft.missing_fields))
        else:
            parts.append("\u8349\u7a3f\u5df2\u5177\u5907\u53d1\u5e03\u6216\u66f4\u65b0\u6240\u9700\u5fc5\u586b\u5b57\u6bb5\uff0c\u4f60\u53ef\u4ee5\u7ee7\u7eed\u4fee\u6539\uff0c\u6216\u76f4\u63a5\u8981\u6c42\u6211\u53d1\u5e03\u6216\u66f4\u65b0\u3002")
        return "\n".join(parts)

    def _build_my_news_list_reply(self, result: dict) -> str:
        items = result.get("list") or []
        if not items:
            return "\u4f60\u5f53\u524d\u8fd8\u6ca1\u6709\u5df2\u53d1\u5e03\u7684\u65b0\u95fb\u3002"

        lines = ["\u6211\u627e\u5230\u4e86\u8fd9\u4e9b\u5df2\u53d1\u5e03\u65b0\u95fb\uff1a"]
        for index, item in enumerate(items[:5], start=1):
            lines.append(f"{index}. [{item.get('id')}] {item.get('title')}")
        if result.get("total", 0) > len(items[:5]):
            lines.append(f"\u5f53\u524d\u5171 {result.get('total', 0)} \u7bc7\uff0c\u8fd9\u91cc\u5148\u5c55\u793a\u524d {len(items[:5])} \u7bc7\u3002")
        return "\n".join(lines)

    def _build_my_news_detail_reply(self, news_item) -> str:
        if not news_item:
            return "\u5f53\u524d\u6ca1\u6709\u627e\u5230\u5bf9\u5e94\u7684\u5df2\u53d1\u5e03\u65b0\u95fb\u3002"

        parts = [f"\u5df2\u53d1\u5e03\u65b0\u95fb\u8be6\u60c5\uff1a{news_item.title}"]
        if news_item.description:
            parts.append(f"\u6458\u8981\uff1a{news_item.description}")
        if news_item.image:
            parts.append(f"\u5c01\u9762\u56fe\uff1a{news_item.image}")
        preview = (news_item.content or "").strip()
        if len(preview) > 180:
            preview = preview[:180].rstrip() + "..."
        if preview:
            parts.append(f"\u6b63\u6587\u9884\u89c8\uff1a{preview}")
        parts.append(f"\u65b0\u95fb ID\uff1a{news_item.id}")
        return "\n".join(parts)

    async def _finalize_turn(self, session_store, session_id: str) -> tuple[list[dict], list[dict]]:
        final_messages = await session_store.get_messages(session_id)
        trimmed_messages = self.memory_manager.trim_messages(final_messages)
        await session_store.replace_messages(session_id, trimmed_messages)
        await self.agent_memory_manager.update_after_reply(
            session_store=session_store,
            session_id=session_id,
            messages=await session_store.get_messages(session_id),
        )
        return final_messages, trimmed_messages

    async def _compose_draft(self, db, current_user, session_id: str, clean_message: str, current_draft):
        categories = await get_categories(db, skip=0, limit=200)
        llm_draft_result = await self.llm_provider.generate_news_draft(
            user_message=clean_message,
            current_draft=current_draft.model_dump(mode="json", by_alias=True) if current_draft else None,
            categories=categories or [],
        )
        draft_patch = {
            key: llm_draft_result.get(key)
            for key in ["title", "description", "content", "image", "categoryId", "sourceMode"]
            if key in llm_draft_result and llm_draft_result.get(key) is not None
        }

        updated_draft = current_draft
        draft_updated = False
        if draft_patch:
            updated_draft = await self.agent_draft_service.update_current_draft(
                current_user=current_user,
                session_id=session_id,
                patch=draft_patch,
                replace=bool(llm_draft_result.get("replace", current_draft is None)),
            )
            draft_updated = True

        reply = self._build_draft_preview_reply(
            llm_draft_result.get("reply") or "\u6211\u5df2\u7ecf\u66f4\u65b0\u4e86\u5f53\u524d\u65b0\u95fb\u8349\u7a3f\u3002",
            updated_draft,
        ) if updated_draft else (llm_draft_result.get("reply") or "\u6211\u8fd8\u6ca1\u80fd\u751f\u6210\u6709\u6548\u8349\u7a3f\uff0c\u8bf7\u8865\u5145\u66f4\u591a\u7ec6\u8282\u3002")
        return updated_draft, draft_updated, reply

    async def _resolve_user_news_target(self, db, current_user, message: str, current_draft=None):
        news_id = self._extract_news_id(message)
        if news_id is not None:
            return await get_user_news_detail(db, current_user.id, news_id)

        lower_message = message.lower()
        if current_draft and getattr(current_draft, "source_news_id", None) and any(
            keyword in lower_message for keyword in ["\u8fd9\u7bc7", "\u8fd9\u6761", "\u5f53\u524d\u8fd9\u7bc7", "\u5f53\u524d\u7a3f\u5b50", "\u5f53\u524d\u8fd9\u6761", "\u8fd9\u7bc7\u5df2\u53d1\u5e03"]
        ):
            return await get_user_news_detail(db, current_user.id, int(current_draft.source_news_id))

        if any(keyword in lower_message for keyword in ["\u521a\u53d1\u5e03", "\u4e0a\u4e00\u7bc7", "\u4e0a\u4e00\u6761", "\u6700\u8fd1\u53d1\u5e03", "\u6700\u65b0\u53d1\u5e03"]):
            rows, _total = await get_user_news_list(
                db=db,
                user_id=current_user.id,
                skip=0,
                limit=1,
                category_id=None,
                keyword=None,
            )
            return rows[0] if rows else None

        return None

    async def _rebuild_confirmable_arguments(
        self,
        db,
        current_user,
        session_id: str,
        tool_name: str,
        tool_registry,
        message: str = "",
        current_draft=None,
    ) -> tuple[dict | None, any, str | None]:
        """Rebuild confirmable tool arguments from backend state.

        Returns (candidate_dict, draft_or_target, error_reply).
        Never trusts the model's arguments for high-risk actions — the backend is the source of truth.
        """
        if tool_name == "news.publish":
            return await self._build_publish_candidate(current_user, session_id, tool_registry)
        if tool_name == "news.update_my_news":
            return await self._build_update_candidate(current_user, session_id, tool_registry)
        if tool_name == "news.delete_my_news":
            return await self._build_delete_candidate(db, current_user, session_id, tool_registry, message, current_draft)
        return None, None, f"未知的高风险操作: {tool_name}"

    async def _build_publish_candidate(self, current_user, session_id: str, tool_registry):
        draft = await self.agent_draft_service.get_current_draft(current_user, session_id)
        if not draft:
            return None, None, ZH_PUBLISH_NO_DRAFT
        if draft.missing_fields:
            return None, draft, "\u5f53\u524d\u8349\u7a3f\u8fd8\u4e0d\u80fd\u53d1\u5e03\uff0c\u7f3a\u5c11\u5b57\u6bb5\uff1a" + "\u3001".join(draft.missing_fields)

        tool = tool_registry.get_tool("news.publish")
        if not tool:
            return None, draft, "\u5f53\u524d\u672a\u542f\u7528\u53d1\u5e03\u5de5\u5177\u3002"

        arguments = {
            "draftId": draft.draft_id,
            "draftVersion": draft.version,
            "title": draft.title,
            "description": draft.description,
            "content": draft.content,
            "image": draft.image,
            "categoryId": draft.category_id,
        }
        return {
            "toolName": "news.publish",
            "arguments": arguments,
            "confirmationMessage": tool.build_confirmation_message(arguments),
        }, draft, None

    async def _build_update_candidate(self, current_user, session_id: str, tool_registry):
        draft = await self.agent_draft_service.get_current_draft(current_user, session_id)
        if not draft:
            return None, None, ZH_UPDATE_NO_DRAFT
        if not draft.source_news_id:
            return None, draft, "\u5f53\u524d\u8349\u7a3f\u4e0d\u662f\u57fa\u4e8e\u5df2\u53d1\u5e03\u65b0\u95fb\u521b\u5efa\uff0c\u65e0\u6cd5\u6267\u884c\u66f4\u65b0\u3002"
        if draft.missing_fields:
            return None, draft, "\u5f53\u524d\u8349\u7a3f\u8fd8\u4e0d\u80fd\u66f4\u65b0\uff0c\u7f3a\u5c11\u5b57\u6bb5\uff1a" + "\u3001".join(draft.missing_fields)

        tool = tool_registry.get_tool("news.update_my_news")
        if not tool:
            return None, draft, "\u5f53\u524d\u672a\u542f\u7528\u66f4\u65b0\u5de5\u5177\u3002"

        arguments = {
            "draftId": draft.draft_id,
            "draftVersion": draft.version,
            "newsId": draft.source_news_id,
            "sourceNewsTitle": draft.source_news_title,
            "title": draft.title,
            "description": draft.description,
            "content": draft.content,
            "image": draft.image,
            "categoryId": draft.category_id,
        }
        return {
            "toolName": "news.update_my_news",
            "arguments": arguments,
            "confirmationMessage": tool.build_confirmation_message(arguments),
        }, draft, None

    async def _build_delete_candidate(self, db, current_user, session_id: str, tool_registry, message: str, current_draft):
        _ = session_id
        target = await self._resolve_user_news_target(
            db=db,
            current_user=current_user,
            message=message,
            current_draft=current_draft,
        )
        if not target:
            return None, None, ZH_DELETE_TARGET_UNKNOWN

        tool = tool_registry.get_tool("news.delete_my_news")
        if not tool:
            return None, target, "\u5f53\u524d\u672a\u542f\u7528\u5220\u9664\u5de5\u5177\u3002"

        arguments = {
            "newsId": target.id,
            "title": target.title,
        }
        return {
            "toolName": "news.delete_my_news",
            "arguments": arguments,
            "confirmationMessage": tool.build_confirmation_message(arguments),
        }, target, None

    async def chat(
            self,
            session_id: str | None,
            message: str,
            current_user: User | None = None,
    ) -> AgentChatResponse:
        clean_message = message.strip()
        user_id = current_user.id if current_user else None

        async with AsyncSessionLocal() as db:
            session_store = self._build_session_store(db)
            current_session_id = await session_store.get_or_create_session(
                session_id=session_id,
                user_id=user_id,
            )
            history_before = await session_store.get_messages(current_session_id)

            logger.info(
                "agent_chat start user_id=%s session_id=%s message=%s",
                user_id,
                current_session_id,
                clean_message[:200],
            )

            await session_store.append_message(
                current_session_id,
                role="user",
                content=clean_message,
            )

            tool_registry = ToolRegistry(
                db=db,
                current_user=current_user,
                session_id=current_session_id,
            )

            direct_pending = self._build_direct_pending_candidate(clean_message, tool_registry)
            if direct_pending and current_user:
                pending_action = await self.agent_action_service.create_pending_action(
                    current_user=current_user,
                    session_id=current_session_id,
                    tool_name=direct_pending["toolName"],
                    arguments=direct_pending["arguments"],
                    confirmation_message=direct_pending["confirmationMessage"],
                )
                reply = direct_pending["confirmationMessage"]
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                draft_payload = None
                if current_user:
                    draft_payload = await self.agent_draft_service.get_current_draft(
                        current_user=current_user,
                        session_id=current_session_id,
                    )
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=True,
                    pendingAction=pending_action,
                    draft=draft_payload,
                    draftUpdated=False,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="direct_pending_confirmation",
                        toolCalls=[
                            AgentToolCallDebug(
                                toolName=direct_pending["toolName"],
                                success=False,
                                error="requires confirmation before execution",
                            )
                        ],
                        steps=0,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            current_draft = None
            if current_user:
                current_draft = await self.agent_draft_service.get_current_draft(
                    current_user=current_user,
                    session_id=current_session_id,
                )

            if current_user and self._is_clear_draft_intent(clean_message):
                deleted = await self.agent_draft_service.clear_current_draft(
                    current_user=current_user,
                    session_id=current_session_id,
                )
                reply = ZH_DRAFT_CLEARED if deleted else ZH_DRAFT_EMPTY
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=None,
                    draftUpdated=deleted,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="draft_clear",
                        toolCalls=[],
                        steps=0,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            if current_user and self._is_publish_intent(clean_message):
                publish_candidate, publish_draft, error_reply = await self._build_publish_candidate(
                    current_user=current_user,
                    session_id=current_session_id,
                    tool_registry=tool_registry,
                )
                if publish_candidate:
                    pending_action = await self.agent_action_service.create_pending_action(
                        current_user=current_user,
                        session_id=current_session_id,
                        tool_name=publish_candidate["toolName"],
                        arguments=publish_candidate["arguments"],
                        confirmation_message=publish_candidate["confirmationMessage"],
                    )
                    publish_draft = await self.agent_draft_service.mark_draft_pending_publish(
                        current_user=current_user,
                        session_id=current_session_id,
                    )
                    reply = publish_candidate["confirmationMessage"]
                    await session_store.append_message(current_session_id, role="assistant", content=reply)
                    _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                    return AgentChatResponse(
                        sessionId=current_session_id,
                        reply=reply,
                        historyCount=len(trimmed_messages),
                        requiresConfirmation=True,
                        pendingAction=pending_action,
                        draft=publish_draft,
                        draftUpdated=True,
                        debug=AgentChatDebug(
                            provider=self.llm_provider.name,
                            intent="publish_pending_confirmation",
                            toolCalls=[AgentToolCallDebug(toolName="news.publish", success=False, error="requires confirmation before execution")],
                            steps=0,
                            sessionSummaryUsed=False,
                            userProfileUsed=False,
                        ),
                    )

                reply = error_reply or "\u5f53\u524d\u65e0\u6cd5\u53d1\u5e03\u8349\u7a3f\u3002"
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=publish_draft,
                    draftUpdated=False,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="publish_blocked",
                        toolCalls=[],
                        steps=0,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            if current_user and self._is_my_published_list_intent(clean_message):
                result = await tool_registry.get_tool("news.my_list").execute({"page": 1, "pageSize": 5})
                reply = self._build_my_news_list_reply(result)
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=current_draft,
                    draftUpdated=False,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="my_published_list",
                        toolCalls=[AgentToolCallDebug(toolName="news.my_list", success=True)],
                        steps=1,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            if current_user and self._should_load_published_news_into_draft(clean_message):
                target = await self._resolve_user_news_target(db, current_user, clean_message, current_draft)
                if not target:
                    reply = "\u5f53\u524d\u65e0\u6cd5\u786e\u5b9a\u4f60\u8981\u4fee\u6539\u54ea\u7bc7\u5df2\u53d1\u5e03\u65b0\u95fb\uff0c\u8bf7\u660e\u786e newsId \u6216\u5148\u8ba9\u6211\u6253\u5f00\u90a3\u7bc7\u65b0\u95fb\u3002"
                    await session_store.append_message(current_session_id, role="assistant", content=reply)
                    _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                    return AgentChatResponse(
                        sessionId=current_session_id,
                        reply=reply,
                        historyCount=len(trimmed_messages),
                        requiresConfirmation=False,
                        pendingAction=None,
                        draft=current_draft,
                        draftUpdated=False,
                        debug=AgentChatDebug(
                            provider=self.llm_provider.name,
                            intent="load_published_draft_failed",
                            toolCalls=[],
                            steps=0,
                            sessionSummaryUsed=False,
                            userProfileUsed=False,
                        ),
                    )

                loaded_draft = await self.agent_draft_service.load_published_news_as_current_draft(
                    current_user=current_user,
                    session_id=current_session_id,
                    news_id=target.id,
                )
                draft_updated = True
                if self._is_draft_compose_intent(clean_message, has_current_draft=True):
                    loaded_draft, _inner_updated, reply = await self._compose_draft(
                        db=db,
                        current_user=current_user,
                        session_id=current_session_id,
                        clean_message=clean_message,
                        current_draft=loaded_draft,
                    )
                    draft_updated = True
                else:
                    reply = self._build_draft_preview_reply(
                        "\u6211\u5df2\u7ecf\u628a\u76ee\u6807\u5df2\u53d1\u5e03\u65b0\u95fb\u88c5\u8f7d\u4e3a\u5f53\u524d\u8349\u7a3f\uff0c\u4f60\u53ef\u4ee5\u7ee7\u7eed\u544a\u8bc9\u6211\u60f3\u4fee\u6539\u54ea\u91cc\u3002",
                        loaded_draft,
                    )
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=loaded_draft,
                    draftUpdated=draft_updated,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="load_published_draft",
                        toolCalls=[AgentToolCallDebug(toolName="draft.load_published_news", success=True)],
                        steps=1,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            if current_user and self._is_update_submit_intent(clean_message):
                update_candidate, update_draft, error_reply = await self._build_update_candidate(
                    current_user=current_user,
                    session_id=current_session_id,
                    tool_registry=tool_registry,
                )
                if update_candidate:
                    pending_action = await self.agent_action_service.create_pending_action(
                        current_user=current_user,
                        session_id=current_session_id,
                        tool_name=update_candidate["toolName"],
                        arguments=update_candidate["arguments"],
                        confirmation_message=update_candidate["confirmationMessage"],
                    )
                    reply = update_candidate["confirmationMessage"]
                    await session_store.append_message(current_session_id, role="assistant", content=reply)
                    _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                    return AgentChatResponse(
                        sessionId=current_session_id,
                        reply=reply,
                        historyCount=len(trimmed_messages),
                        requiresConfirmation=True,
                        pendingAction=pending_action,
                        draft=update_draft,
                        draftUpdated=False,
                        debug=AgentChatDebug(
                            provider=self.llm_provider.name,
                            intent="update_pending_confirmation",
                            toolCalls=[AgentToolCallDebug(toolName="news.update_my_news", success=False, error="requires confirmation before execution")],
                            steps=0,
                            sessionSummaryUsed=False,
                            userProfileUsed=False,
                        ),
                    )

                reply = error_reply or "\u5f53\u524d\u65e0\u6cd5\u66f4\u65b0\u8fd9\u7bc7\u5df2\u53d1\u5e03\u65b0\u95fb\u3002"
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=update_draft,
                    draftUpdated=False,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="update_blocked",
                        toolCalls=[],
                        steps=0,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            if current_user and self._is_delete_published_news_intent(clean_message):
                delete_candidate, _target, error_reply = await self._build_delete_candidate(
                    db=db,
                    current_user=current_user,
                    session_id=current_session_id,
                    tool_registry=tool_registry,
                    message=clean_message,
                    current_draft=current_draft,
                )
                if delete_candidate:
                    pending_action = await self.agent_action_service.create_pending_action(
                        current_user=current_user,
                        session_id=current_session_id,
                        tool_name=delete_candidate["toolName"],
                        arguments=delete_candidate["arguments"],
                        confirmation_message=delete_candidate["confirmationMessage"],
                    )
                    reply = delete_candidate["confirmationMessage"]
                    await session_store.append_message(current_session_id, role="assistant", content=reply)
                    _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                    return AgentChatResponse(
                        sessionId=current_session_id,
                        reply=reply,
                        historyCount=len(trimmed_messages),
                        requiresConfirmation=True,
                        pendingAction=pending_action,
                        draft=current_draft,
                        draftUpdated=False,
                        debug=AgentChatDebug(
                            provider=self.llm_provider.name,
                            intent="delete_pending_confirmation",
                            toolCalls=[AgentToolCallDebug(toolName="news.delete_my_news", success=False, error="requires confirmation before execution")],
                            steps=0,
                            sessionSummaryUsed=False,
                            userProfileUsed=False,
                        ),
                    )

                reply = error_reply or "\u5f53\u524d\u65e0\u6cd5\u5220\u9664\u8fd9\u7bc7\u5df2\u53d1\u5e03\u65b0\u95fb\u3002"
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=current_draft,
                    draftUpdated=False,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="delete_blocked",
                        toolCalls=[],
                        steps=0,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            if current_user and self._is_my_published_detail_intent(clean_message):
                target = await self._resolve_user_news_target(db, current_user, clean_message, current_draft)
                reply = self._build_my_news_detail_reply(target)
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=current_draft,
                    draftUpdated=False,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="my_published_detail",
                        toolCalls=[AgentToolCallDebug(toolName="news.my_detail", success=bool(target), error=None if target else "not found")],
                        steps=1,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            if current_user and self._is_draft_compose_intent(clean_message, current_draft is not None):
                updated_draft, draft_updated, reply = await self._compose_draft(
                    db=db,
                    current_user=current_user,
                    session_id=current_session_id,
                    clean_message=clean_message,
                    current_draft=current_draft,
                )
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                return AgentChatResponse(
                    sessionId=current_session_id,
                    reply=reply,
                    historyCount=len(trimmed_messages),
                    requiresConfirmation=False,
                    pendingAction=None,
                    draft=updated_draft,
                    draftUpdated=draft_updated,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name,
                        intent="draft_compose",
                        toolCalls=[],
                        steps=0,
                        sessionSummaryUsed=False,
                        userProfileUsed=False,
                    ),
                )

            memory_result = await self.agent_memory_manager.build_memory_context(
                session_store=session_store,
                session_id=current_session_id,
                messages=history_before,
                db=db,
                current_user=current_user,
            )
            react_runtime = ReActRuntime(
                llm_provider=self.llm_provider,
                tool_registry=tool_registry,
            )
            run_result = await react_runtime.run(
                user_message=clean_message,
                context_messages=history_before,
                memory_context=memory_result["memory_context"] or None,
            )

            pending_action = None
            draft_updated = False
            if run_result.requires_confirmation and run_result.pending_confirmation and current_user:
                pending_tool_name = run_result.pending_confirmation["toolName"]
                pending_arguments = run_result.pending_confirmation["arguments"]
                pending_confirmation_message = run_result.pending_confirmation["confirmationMessage"]

                if pending_tool_name in ("news.publish", "news.update_my_news", "news.delete_my_news"):
                    candidate, _payload, error_reply = await self._rebuild_confirmable_arguments(
                        db=db,
                        current_user=current_user,
                        session_id=current_session_id,
                        tool_name=pending_tool_name,
                        tool_registry=tool_registry,
                        message=clean_message,
                        current_draft=current_draft,
                    )
                    if candidate:
                        pending_arguments = candidate["arguments"]
                        pending_confirmation_message = candidate["confirmationMessage"]
                    else:
                        run_result = ReActRunResult(
                            reply=error_reply or f"\u65e0\u6cd5\u5b8c\u6210 {pending_tool_name} \u64cd\u4f5c",
                            intent=f"{pending_tool_name}_candidate_error",
                            tool_debug_records=run_result.tool_debug_records,
                            steps=run_result.steps,
                            requires_confirmation=False,
                            pending_confirmation=None,
                        )

                if run_result.requires_confirmation and pending_tool_name:
                    pending_action = await self.agent_action_service.create_pending_action(
                        current_user=current_user,
                        session_id=current_session_id,
                        tool_name=pending_tool_name,
                        arguments=pending_arguments,
                        confirmation_message=pending_confirmation_message,
                    )
                    if pending_tool_name == "news.publish":
                        await self.agent_draft_service.mark_draft_pending_publish(
                            current_user=current_user,
                            session_id=current_session_id,
                        )
                        draft_updated = True

            await session_store.append_message(current_session_id, role="assistant", content=run_result.reply)
            _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)

            draft_payload = None
            if current_user:
                draft_payload = await self.agent_draft_service.get_current_draft(
                    current_user=current_user,
                    session_id=current_session_id,
                )

        tool_debug_records = [
            AgentToolCallDebug(
                toolName=item["toolName"],
                success=item["success"],
                error=item.get("error"),
            )
            for item in run_result.tool_debug_records
        ]

        logger.info(
            "agent_chat finish user_id=%s session_id=%s intent=%s requires_confirmation=%s",
            user_id,
            current_session_id,
            run_result.intent,
            run_result.requires_confirmation,
        )
        return AgentChatResponse(
            sessionId=current_session_id,
            reply=run_result.reply,
            historyCount=len(trimmed_messages),
            requiresConfirmation=run_result.requires_confirmation,
            pendingAction=pending_action,
            draft=draft_payload,
            draftUpdated=draft_updated,
            debug=AgentChatDebug(
                provider=self.llm_provider.name,
                intent=run_result.intent,
                toolCalls=tool_debug_records,
                steps=run_result.steps,
                sessionSummaryUsed=memory_result["session_summary_used"],
                userProfileUsed=memory_result["user_profile_used"],
            ),
        )

    async def chat_stream(
            self,
            session_id: str | None,
            message: str,
            current_user: User | None = None,
    ):
        """Async generator yielding SSE event tuples for streaming chat.

        Yields ("event_type", payload_dict) tuples.
        For fast pre-interception paths, yields the final reply in small chunks.
        For ReAct fallback, streams the reply via run_with_stream().
        """
        clean_message = message.strip()
        user_id = current_user.id if current_user else None

        async with AsyncSessionLocal() as db:
            session_store = self._build_session_store(db)
            current_session_id = await session_store.get_or_create_session(
                session_id=session_id,
                user_id=user_id,
            )
            history_before = await session_store.get_messages(current_session_id)

            logger.info(
                "agent_chat_stream start user_id=%s session_id=%s message=%s",
                user_id,
                current_session_id,
                clean_message[:200],
            )

            await session_store.append_message(current_session_id, role="user", content=clean_message)

            tool_registry = ToolRegistry(db=db, current_user=current_user, session_id=current_session_id)

            # Login rejection
            if current_user is None:
                reply = ZH_LOGIN_REQUIRED
                yield ("message_start", {"sessionId": current_session_id or ""})
                for i in range(0, len(reply), 8):
                    yield ("message_chunk", {"delta": reply[i:i + 8]})
                yield ("message_end", {
                    "code": 200,
                    "message": "请先登录后再使用新闻智能助手",
                    "data": self.build_login_required_response(current_session_id),
                })
                return

            # Direct pending (favorite.add/remove, history.clear)
            direct_pending = self._build_direct_pending_candidate(clean_message, tool_registry)
            if direct_pending:
                pending_action = await self.agent_action_service.create_pending_action(
                    current_user=current_user,
                    session_id=current_session_id,
                    tool_name=direct_pending["toolName"],
                    arguments=direct_pending["arguments"],
                    confirmation_message=direct_pending["confirmationMessage"],
                )
                reply = direct_pending["confirmationMessage"]
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                draft_payload = await self.agent_draft_service.get_current_draft(
                    current_user=current_user, session_id=current_session_id,
                )
                yield ("message_start", {"sessionId": current_session_id})
                for i in range(0, len(reply), 8):
                    yield ("message_chunk", {"delta": reply[i:i + 8]})
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": AgentChatResponse(
                        sessionId=current_session_id,
                        reply=reply,
                        historyCount=len(trimmed_messages),
                        requiresConfirmation=True,
                        pendingAction=pending_action,
                        draft=draft_payload,
                        draftUpdated=False,
                        debug=AgentChatDebug(
                            provider=self.llm_provider.name,
                            intent="direct_pending_confirmation",
                            toolCalls=[AgentToolCallDebug(toolName=direct_pending["toolName"], success=False, error="requires confirmation before execution")],
                            steps=0,
                            sessionSummaryUsed=False,
                            userProfileUsed=False,
                        ),
                    ),
                })
                return

            current_draft = await self.agent_draft_service.get_current_draft(
                current_user=current_user, session_id=current_session_id,
            )

            # Clear draft
            if self._is_clear_draft_intent(clean_message):
                deleted = await self.agent_draft_service.clear_current_draft(
                    current_user=current_user, session_id=current_session_id,
                )
                reply = ZH_DRAFT_CLEARED if deleted else ZH_DRAFT_EMPTY
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                yield ("message_start", {"sessionId": current_session_id})
                for i in range(0, len(reply), 8):
                    yield ("message_chunk", {"delta": reply[i:i + 8]})
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": AgentChatResponse(
                        sessionId=current_session_id,
                        reply=reply,
                        historyCount=len(trimmed_messages),
                        requiresConfirmation=False,
                        pendingAction=None,
                        draft=None,
                        draftUpdated=deleted,
                        debug=AgentChatDebug(provider=self.llm_provider.name, intent="draft_clear", toolCalls=[], steps=0, sessionSummaryUsed=False, userProfileUsed=False),
                    ),
                })
                return

            # Publish intent
            if self._is_publish_intent(clean_message):
                async for event in self._stream_confirmable_path(
                    session_store=session_store,
                    current_session_id=current_session_id,
                    current_user=current_user,
                    tool_registry=tool_registry,
                    tool_name="news.publish",
                    db=db,
                    message=clean_message,
                    current_draft=current_draft,
                    mark_pending=True,
                ):
                    yield event
                return

            # My published list
            if self._is_my_published_list_intent(clean_message):
                result = await tool_registry.get_tool("news.my_list").execute({"page": 1, "pageSize": 5})
                reply = self._build_my_news_list_reply(result)
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                yield ("message_start", {"sessionId": current_session_id})
                for i in range(0, len(reply), 8):
                    yield ("message_chunk", {"delta": reply[i:i + 8]})
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": AgentChatResponse(
                        sessionId=current_session_id,
                        reply=reply,
                        historyCount=len(trimmed_messages),
                        requiresConfirmation=False,
                        pendingAction=None,
                        draft=current_draft,
                        draftUpdated=False,
                        debug=AgentChatDebug(provider=self.llm_provider.name, intent="my_published_list", toolCalls=[AgentToolCallDebug(toolName="news.my_list", success=True)], steps=1, sessionSummaryUsed=False, userProfileUsed=False),
                    ),
                })
                return

            # Load published news into draft
            if self._should_load_published_news_into_draft(clean_message):
                target = await self._resolve_user_news_target(db, current_user, clean_message, current_draft)
                if not target:
                    reply = "当前无法确定你要修改哪篇已发布新闻，请明确 newsId 或先让我打开那篇新闻。"
                    await session_store.append_message(current_session_id, role="assistant", content=reply)
                    _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                    yield ("message_start", {"sessionId": current_session_id})
                    for i in range(0, len(reply), 8):
                        yield ("message_chunk", {"delta": reply[i:i + 8]})
                    yield ("message_end", {
                        "code": 200,
                        "message": "新闻智能助手回复成功",
                        "data": AgentChatResponse(
                            sessionId=current_session_id, reply=reply, historyCount=len(trimmed_messages),
                            requiresConfirmation=False, pendingAction=None, draft=current_draft, draftUpdated=False,
                            debug=AgentChatDebug(provider=self.llm_provider.name, intent="load_published_draft_failed", toolCalls=[], steps=0, sessionSummaryUsed=False, userProfileUsed=False),
                        ),
                    })
                    return

                loaded_draft = await self.agent_draft_service.load_published_news_as_current_draft(
                    current_user=current_user, session_id=current_session_id, news_id=target.id,
                )
                draft_updated = True
                if self._is_draft_compose_intent(clean_message, has_current_draft=True):
                    loaded_draft, _inner_updated, reply = await self._compose_draft(
                        db=db, current_user=current_user, session_id=current_session_id,
                        clean_message=clean_message, current_draft=loaded_draft,
                    )
                else:
                    reply = self._build_draft_preview_reply("我已经把目标已发布新闻装载为当前草稿，你可以继续告诉我想修改哪里。", loaded_draft)
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                yield ("message_start", {"sessionId": current_session_id})
                for i in range(0, len(reply), 8):
                    yield ("message_chunk", {"delta": reply[i:i + 8]})
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": AgentChatResponse(
                        sessionId=current_session_id, reply=reply, historyCount=len(trimmed_messages),
                        requiresConfirmation=False, pendingAction=None, draft=loaded_draft, draftUpdated=draft_updated,
                        debug=AgentChatDebug(provider=self.llm_provider.name, intent="load_published_draft", toolCalls=[AgentToolCallDebug(toolName="draft.load_published_news", success=True)], steps=1, sessionSummaryUsed=False, userProfileUsed=False),
                    ),
                })
                return

            # Update submit
            if self._is_update_submit_intent(clean_message):
                async for event in self._stream_confirmable_path(
                    session_store=session_store,
                    current_session_id=current_session_id,
                    current_user=current_user,
                    tool_registry=tool_registry,
                    tool_name="news.update_my_news",
                    db=db,
                    message=clean_message,
                    current_draft=current_draft,
                ):
                    yield event
                return

            # Delete intent
            if self._is_delete_published_news_intent(clean_message):
                async for event in self._stream_confirmable_path(
                    session_store=session_store,
                    current_session_id=current_session_id,
                    current_user=current_user,
                    tool_registry=tool_registry,
                    tool_name="news.delete_my_news",
                    db=db,
                    message=clean_message,
                    current_draft=current_draft,
                ):
                    yield event
                return

            # My published detail
            if self._is_my_published_detail_intent(clean_message):
                target = await self._resolve_user_news_target(db, current_user, clean_message, current_draft)
                reply = self._build_my_news_detail_reply(target)
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                yield ("message_start", {"sessionId": current_session_id})
                for i in range(0, len(reply), 8):
                    yield ("message_chunk", {"delta": reply[i:i + 8]})
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": AgentChatResponse(
                        sessionId=current_session_id, reply=reply, historyCount=len(trimmed_messages),
                        requiresConfirmation=False, pendingAction=None, draft=current_draft, draftUpdated=False,
                        debug=AgentChatDebug(provider=self.llm_provider.name, intent="my_published_detail", toolCalls=[AgentToolCallDebug(toolName="news.my_detail", success=bool(target), error=None if target else "not found")], steps=1, sessionSummaryUsed=False, userProfileUsed=False),
                    ),
                })
                return

            # Draft compose
            if self._is_draft_compose_intent(clean_message, current_draft is not None):
                updated_draft, draft_updated, reply = await self._compose_draft(
                    db=db, current_user=current_user, session_id=current_session_id,
                    clean_message=clean_message, current_draft=current_draft,
                )
                await session_store.append_message(current_session_id, role="assistant", content=reply)
                _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
                yield ("message_start", {"sessionId": current_session_id})
                for i in range(0, len(reply), 8):
                    yield ("message_chunk", {"delta": reply[i:i + 8]})
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": AgentChatResponse(
                        sessionId=current_session_id, reply=reply, historyCount=len(trimmed_messages),
                        requiresConfirmation=False, pendingAction=None, draft=updated_draft, draftUpdated=draft_updated,
                        debug=AgentChatDebug(provider=self.llm_provider.name, intent="draft_compose", toolCalls=[], steps=0, sessionSummaryUsed=False, userProfileUsed=False),
                    ),
                })
                return

            # ReAct fallback with streaming
            memory_result = await self.agent_memory_manager.build_memory_context(
                session_store=session_store, session_id=current_session_id,
                messages=history_before, db=db, current_user=current_user,
            )
            react_runtime = ReActRuntime(llm_provider=self.llm_provider, tool_registry=tool_registry)

            yield ("message_start", {"sessionId": current_session_id})

            all_reply = ""
            run_result = None
            async for event_type, payload in react_runtime.run_with_stream(
                user_message=clean_message,
                context_messages=history_before,
                memory_context=memory_result["memory_context"] or None,
            ):
                if event_type == "delta":
                    all_reply += payload["content"]
                    yield ("message_chunk", {"delta": payload["content"]})
                elif event_type == "final_result":
                    run_result = payload

            if run_result is None:
                run_result = ReActRunResult(
                    reply=all_reply or "模型没有返回有效内容，请稍后再试。",
                    intent="chat",
                )

            # Rebuild confirmable arguments if needed
            pending_action = None
            draft_updated = False
            if run_result.requires_confirmation and run_result.pending_confirmation and current_user:
                pending_tool_name = run_result.pending_confirmation["toolName"]
                pending_arguments = run_result.pending_confirmation["arguments"]
                pending_confirmation_message = run_result.pending_confirmation["confirmationMessage"]

                if pending_tool_name in ("news.publish", "news.update_my_news", "news.delete_my_news"):
                    candidate, _payload, error_reply = await self._rebuild_confirmable_arguments(
                        db=db, current_user=current_user, session_id=current_session_id,
                        tool_name=pending_tool_name, tool_registry=tool_registry,
                        message=clean_message, current_draft=current_draft,
                    )
                    if candidate:
                        pending_arguments = candidate["arguments"]
                        pending_confirmation_message = candidate["confirmationMessage"]
                    else:
                        run_result = ReActRunResult(
                            reply=error_reply or f"无法完成 {pending_tool_name} 操作",
                            intent=f"{pending_tool_name}_candidate_error",
                            tool_debug_records=run_result.tool_debug_records,
                            steps=run_result.steps,
                            requires_confirmation=False,
                            pending_confirmation=None,
                        )

                if run_result.requires_confirmation:
                    pending_action = await self.agent_action_service.create_pending_action(
                        current_user=current_user, session_id=current_session_id,
                        tool_name=pending_tool_name, arguments=pending_arguments,
                        confirmation_message=pending_confirmation_message,
                    )
                    if pending_tool_name == "news.publish":
                        await self.agent_draft_service.mark_draft_pending_publish(
                            current_user=current_user, session_id=current_session_id,
                        )
                        draft_updated = True

            await session_store.append_message(current_session_id, role="assistant", content=run_result.reply)
            _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)

            draft_payload = None
            if current_user:
                draft_payload = await self.agent_draft_service.get_current_draft(
                    current_user=current_user, session_id=current_session_id,
                )

        tool_debug_records = [
            AgentToolCallDebug(toolName=item["toolName"], success=item["success"], error=item.get("error"))
            for item in run_result.tool_debug_records
        ]

        logger.info(
            "agent_chat_stream finish user_id=%s session_id=%s intent=%s requires_confirmation=%s",
            user_id, current_session_id, run_result.intent, run_result.requires_confirmation,
        )
        yield ("message_end", {
            "code": 200,
            "message": "新闻智能助手回复成功",
            "data": AgentChatResponse(
                sessionId=current_session_id,
                reply=run_result.reply,
                historyCount=len(trimmed_messages),
                requiresConfirmation=run_result.requires_confirmation,
                pendingAction=pending_action,
                draft=draft_payload,
                draftUpdated=draft_updated,
                debug=AgentChatDebug(
                    provider=self.llm_provider.name,
                    intent=run_result.intent,
                    toolCalls=tool_debug_records,
                    steps=run_result.steps,
                    sessionSummaryUsed=memory_result["session_summary_used"],
                    userProfileUsed=memory_result["user_profile_used"],
                ),
            ),
        })

    async def _stream_confirmable_path(
            self,
            session_store,
            current_session_id: str,
            current_user,
            tool_registry,
            tool_name: str,
            db,
            message: str = "",
            current_draft=None,
            mark_pending: bool = False,
    ):
        """Stream helper for confirmable action paths (publish, update, delete)."""
        candidate, draft_or_target, error_reply = await self._rebuild_confirmable_arguments(
            db=db, current_user=current_user, session_id=current_session_id,
            tool_name=tool_name, tool_registry=tool_registry,
            message=message, current_draft=current_draft,
        )
        intent_base = tool_name.replace(".", "_")
        if candidate:
            pending_action = await self.agent_action_service.create_pending_action(
                current_user=current_user, session_id=current_session_id,
                tool_name=candidate["toolName"], arguments=candidate["arguments"],
                confirmation_message=candidate["confirmationMessage"],
            )
            if mark_pending and tool_name == "news.publish":
                draft_or_target = await self.agent_draft_service.mark_draft_pending_publish(
                    current_user=current_user, session_id=current_session_id,
                )
            reply = candidate["confirmationMessage"]
            await session_store.append_message(current_session_id, role="assistant", content=reply)
            _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
            yield ("message_start", {"sessionId": current_session_id})
            for i in range(0, len(reply), 8):
                yield ("message_chunk", {"delta": reply[i:i + 8]})
            yield ("message_end", {
                "code": 200,
                "message": "新闻智能助手回复成功",
                "data": AgentChatResponse(
                    sessionId=current_session_id, reply=reply, historyCount=len(trimmed_messages),
                    requiresConfirmation=True, pendingAction=pending_action,
                    draft=draft_or_target if mark_pending else current_draft,
                    draftUpdated=mark_pending,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name, intent=f"{intent_base}_pending_confirmation",
                        toolCalls=[AgentToolCallDebug(toolName=tool_name, success=False, error="requires confirmation before execution")],
                        steps=0, sessionSummaryUsed=False, userProfileUsed=False,
                    ),
                ),
            })
        else:
            reply = error_reply or f"当前无法执行 {tool_name}"
            await session_store.append_message(current_session_id, role="assistant", content=reply)
            _final_messages, trimmed_messages = await self._finalize_turn(session_store, current_session_id)
            yield ("message_start", {"sessionId": current_session_id})
            for i in range(0, len(reply), 8):
                yield ("message_chunk", {"delta": reply[i:i + 8]})
            yield ("message_end", {
                "code": 200,
                "message": "新闻智能助手回复成功",
                "data": AgentChatResponse(
                    sessionId=current_session_id, reply=reply, historyCount=len(trimmed_messages),
                    requiresConfirmation=False, pendingAction=None,
                    draft=current_draft, draftUpdated=False,
                    debug=AgentChatDebug(
                        provider=self.llm_provider.name, intent=f"{intent_base}_blocked",
                        toolCalls=[], steps=0, sessionSummaryUsed=False, userProfileUsed=False,
                    ),
                ),
            })
