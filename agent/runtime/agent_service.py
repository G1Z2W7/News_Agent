import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from config.db_conf import AsyncSessionLocal
from crud.news_cache import get_categories, get_user_news_detail, get_user_news_list
from agent.llm.factory import build_llm_provider
from agent.memory.context_memory import ContextMemoryManager
from agent.memory.manager import AgentMemoryManager
from agent.runtime.agent_action_service import AgentActionService
from agent.runtime.complex_task_router import ComplexTaskRouter
from agent.runtime.cover_image_service import CoverImageService
from agent.runtime.agent_draft_service import AgentDraftService
from agent.runtime.db_session_store import DatabaseSessionStore
from agent.runtime.multimodal_context_service import MultimodalContextService
from agent.runtime.plan_validator import PlanValidator
from agent.runtime.react_runtime import ReActRunResult, ReActRuntime
from agent.runtime.session_store import InMemorySessionStore
from agent.runtime.task_orchestrator import TaskOrchestrator
from agent.runtime.task_planner import TaskPlanner
from agent.schemas.chat import AgentChatDebug, AgentChatResponse, AgentToolCallDebug
from agent.tools.registry import ToolRegistry
from models.users import User
from utils.config_utils import AGENT_MAX_CONTEXT_MESSAGES, AGENT_SESSION_STORE_BACKEND

logger = logging.getLogger(__name__)

ZH_LOGIN_REQUIRED = "请先登录后再使用新闻智能助手。"
ZH_PUBLISH_NO_DRAFT = "当前没有可发布的草稿，请先让我帮你生成或整理一篇新闻草稿。"
ZH_UPDATE_NO_DRAFT = "当前没有可更新的草稿，请先加载一篇已发布新闻再修改。"
ZH_DELETE_TARGET_UNKNOWN = "当前无法确定你要删除哪篇已发布新闻。你可以先说“列出我发布的新闻”，再告诉我删除哪一篇。"


# Turn dataclasses

@dataclass
class TurnContext:
    """All state needed to process one conversation turn."""
    db: Any
    current_user: Any  # User | None
    session_id: str
    session_store: Any
    tool_registry: Any
    clean_message: str
    attachments: list[Any]
    current_draft: Any  # AgentDraftPayload | None
    multimodal_context: str | None
    multimodal_payload: dict[str, Any] | None
    history_before: list[dict]
    service: Any  # AgentService
    run_id: str

    @property
    def user_id(self) -> int | None:
        return self.current_user.id if self.current_user else None


@dataclass
class TurnResult:
    """Business-logic result from a turn. No persistence; that's the caller's job."""
    reply: str
    intent: str
    requires_confirmation: bool = False
    pending_action: Any = None  # PendingActionPayload | None
    draft: Any = None           # AgentDraftPayload | None
    draft_updated: bool = False
    tool_debug_records: list[dict[str, Any]] = field(default_factory=list)
    steps: int = 0
    session_summary_used: bool = False
    user_profile_used: bool = False


# AgentService

class AgentService:
    def __init__(self):
        self.memory_manager = ContextMemoryManager(max_messages=AGENT_MAX_CONTEXT_MESSAGES)
        self.llm_provider = build_llm_provider()
        self.agent_memory_manager = AgentMemoryManager(llm_provider=self.llm_provider)
        self.agent_action_service = AgentActionService()
        self.agent_draft_service = AgentDraftService()
        self.cover_image_service = CoverImageService(
            project_root=Path(__file__).resolve().parents[2],
            llm_provider=self.llm_provider,
        )
        self.multimodal_context_service = MultimodalContextService(
            project_root=Path(__file__).resolve().parents[2],
            llm_provider=self.llm_provider,
        )
        self.complex_task_router = ComplexTaskRouter()
        self.task_planner = TaskPlanner(llm_provider=self.llm_provider)
        self.plan_validator = PlanValidator()

    # Session store

    def _build_session_store(self, db):
        if AGENT_SESSION_STORE_BACKEND == "memory":
            return InMemorySessionStore()
        return DatabaseSessionStore(db)

    # Public helpers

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

    # Utility methods

    def _extract_news_id(self, message: str) -> int | None:
        patterns = [
            r"newsid\s*[:=]?\s*(\d+)",
            r"news\s+id\s*[:=]?\s*(\d+)",
            r"新闻id为?\s*(\d+)",
            r"新闻id\s*(\d+)",
            r"id为\s*(\d+)\s*的新闻",
        ]
        for pattern in patterns:
            match = re.search(pattern, message, flags=re.IGNORECASE)
            if match:
                return int(match.group(1))
        return None

    # Turn lifecycle

    async def _finalize_turn(self, session_store, session_id: str) -> tuple[list[dict], list[dict]]:
        final_messages = await session_store.get_messages(session_id)
        trimmed_messages = self.memory_manager.trim_messages(final_messages)
        await self.agent_memory_manager.update_after_reply(
            session_store=session_store,
            session_id=session_id,
            messages=final_messages,
        )
        return final_messages, trimmed_messages

    async def _prepare_turn(
            self, db, session_id: str | None, clean_message: str, current_user, attachments: list[Any] | None = None
    ) -> TurnContext:
        user_id = current_user.id if current_user else None
        session_store = self._build_session_store(db)
        current_session_id = await session_store.get_or_create_session(
            session_id=session_id, user_id=user_id,
        )
        all_messages = await session_store.get_messages(current_session_id)
        history_before = self.memory_manager.trim_messages(all_messages)
        run_id = uuid4().hex

        logger.info(
            "agent_chat start user_id=%s session_id=%s run_id=%s message=%s total_messages=%d",
            user_id, current_session_id, run_id, clean_message[:200], len(all_messages),
        )

        await session_store.append_message(current_session_id, role="user", content=clean_message)

        tool_registry = ToolRegistry(db=db, current_user=current_user, session_id=current_session_id)

        current_draft = None
        if current_user:
            current_draft = await self.agent_draft_service.get_current_draft(
                current_user=current_user, session_id=current_session_id,
            )

        multimodal_payload = None
        multimodal_context = None
        if attachments:
            multimodal_payload = await self.multimodal_context_service.build_context(
                attachments=attachments,
                user_message=clean_message,
            )
            multimodal_context = multimodal_payload.get("combinedSummary") or None

        return TurnContext(
            db=db,
            current_user=current_user,
            session_id=current_session_id,
            session_store=session_store,
            tool_registry=tool_registry,
            clean_message=clean_message,
            attachments=attachments or [],
            current_draft=current_draft,
            multimodal_context=multimodal_context,
            multimodal_payload=multimodal_payload,
            history_before=history_before,
            service=self,
            run_id=run_id,
        )

    async def _finalize_turn_response(
            self, ctx: TurnContext, result: TurnResult,
    ) -> AgentChatResponse:
        """Persist assistant message, trim, update memory, fetch fresh draft, build response."""
        await ctx.session_store.append_message(ctx.session_id, role="assistant", content=result.reply)
        _final_messages, trimmed_messages = await self._finalize_turn(ctx.session_store, ctx.session_id)

        draft_payload = None
        if ctx.current_user:
            draft_payload = await self.agent_draft_service.get_current_draft(
                current_user=ctx.current_user, session_id=ctx.session_id,
            )

        tool_debug_records = [
            AgentToolCallDebug(
                toolName=item["toolName"],
                success=item.get("success", False),
                error=item.get("error"),
            )
            for item in result.tool_debug_records
        ]

        logger.info(
            "agent_chat finish user_id=%s session_id=%s run_id=%s intent=%s requires_confirmation=%s",
            ctx.user_id, ctx.session_id, ctx.run_id, result.intent, result.requires_confirmation,
        )
        return AgentChatResponse(
            sessionId=ctx.session_id,
            reply=result.reply,
            historyCount=len(trimmed_messages),
            requiresConfirmation=result.requires_confirmation,
            pendingAction=result.pending_action,
            draft=draft_payload or result.draft,
            draftUpdated=result.draft_updated,
            debug=AgentChatDebug(
                provider=self.llm_provider.name,
                intent=result.intent,
                toolCalls=tool_debug_records,
                steps=result.steps,
                sessionSummaryUsed=result.session_summary_used,
                userProfileUsed=result.user_profile_used,
            ),
        )

    # News target resolution

    async def _resolve_user_news_target(self, db, current_user, message: str, current_draft=None):
        news_id = self._extract_news_id(message)
        if news_id is not None:
            return await get_user_news_detail(db, current_user.id, news_id)

        lower_message = message.lower()
        if current_draft and getattr(current_draft, "source_news_id", None) and any(
            keyword in lower_message for keyword in ["这篇", "这条", "当前这篇", "当前稿子", "当前这条", "这篇已发布"]
        ):
            return await get_user_news_detail(db, current_user.id, int(current_draft.source_news_id))

        if any(keyword in lower_message for keyword in ["刚发布", "上一篇", "上一条", "最近发布", "最新发布"]):
            rows, _total = await get_user_news_list(
                db=db, user_id=current_user.id, skip=0, limit=1, category_id=None, keyword=None,
            )
            return rows[0] if rows else None

        return None

    # High-risk parameter rebuild

    async def _rebuild_confirmable_arguments(
        self, db, current_user, session_id: str, tool_name: str, tool_registry,
        message: str = "", current_draft=None,
    ) -> tuple[dict | None, any, str | None]:
        if tool_name == "news.publish":
            return await self._build_publish_candidate(current_user, session_id, tool_registry)
        if tool_name == "news.update_my_news":
            return await self._build_update_candidate(current_user, session_id, tool_registry)
        if tool_name == "news.delete_my_news":
            return await self._build_delete_candidate(db, current_user, session_id, tool_registry, message, current_draft)
        return None, None, f"未知的高风险操作：{tool_name}"

    async def _build_publish_candidate(self, current_user, session_id: str, tool_registry):
        draft = await self.agent_draft_service.get_current_draft(current_user, session_id)
        if not draft:
            return None, None, ZH_PUBLISH_NO_DRAFT
        if draft.missing_fields:
            return None, draft, "当前草稿还不能发布，缺少字段：" + "、".join(draft.missing_fields)

        tool = tool_registry.get_tool("news.publish")
        if not tool:
            return None, draft, "当前未启用发布工具。"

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
            return None, draft, "当前草稿不是基于已发布新闻创建，无法执行更新。"
        if draft.missing_fields:
            return None, draft, "当前草稿还不能更新，缺少字段：" + "、".join(draft.missing_fields)

        tool = tool_registry.get_tool("news.update_my_news")
        if not tool:
            return None, draft, "当前未启用更新工具。"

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
        target = await self._resolve_user_news_target(
            db=db, current_user=current_user, message=message, current_draft=current_draft,
        )
        if not target:
            return None, None, ZH_DELETE_TARGET_UNKNOWN

        tool = tool_registry.get_tool("news.delete_my_news")
        if not tool:
            return None, target, "当前未启用删除工具。"

        arguments = {"newsId": target.id, "title": target.title}
        return {
            "toolName": "news.delete_my_news",
            "arguments": arguments,
            "confirmationMessage": tool.build_confirmation_message(arguments),
        }, target, None

    # ReAct runtime

    async def _process_react_confirmation(
            self, ctx: TurnContext, run_result: ReActRunResult,
    ) -> tuple[ReActRunResult, Any, bool]:
        """Handle server-side rebuild for high-risk tool confirmations.

        Returns (updated_run_result, pending_action, draft_updated).
        """
        pending_action = None
        draft_updated = False

        if not (run_result.requires_confirmation and run_result.pending_confirmation and ctx.current_user):
            return run_result, pending_action, draft_updated

        pending_tool_name = run_result.pending_confirmation["toolName"]
        pending_arguments = run_result.pending_confirmation["arguments"]
        pending_confirmation_message = run_result.pending_confirmation["confirmationMessage"]

        if pending_tool_name in ("news.publish", "news.update_my_news", "news.delete_my_news"):
            candidate, _payload, error_reply = await self._rebuild_confirmable_arguments(
                db=ctx.db, current_user=ctx.current_user, session_id=ctx.session_id,
                tool_name=pending_tool_name, tool_registry=ctx.tool_registry,
                message=ctx.clean_message, current_draft=ctx.current_draft,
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
                return run_result, pending_action, draft_updated

        if run_result.requires_confirmation:
            pending_action = await self.agent_action_service.create_pending_action(
                current_user=ctx.current_user, session_id=ctx.session_id,
                tool_name=pending_tool_name, arguments=pending_arguments,
                confirmation_message=pending_confirmation_message,
            )
            if pending_tool_name == "news.publish":
                await self.agent_draft_service.mark_draft_pending_publish(
                    current_user=ctx.current_user, session_id=ctx.session_id,
                )
                draft_updated = True

        return run_result, pending_action, draft_updated

    def _should_generate_draft_from_materials(self, ctx: TurnContext) -> bool:
        if not ctx.attachments or not ctx.multimodal_context:
            return False
        if not any((attachment.type or "").lower() in {"document", "image"} for attachment in ctx.attachments):
            return False

        message = ctx.clean_message.lower()
        drafting_hints = (
            "稿",
            "写",
            "整理",
            "生成",
            "draft",
            "article",
            "rewrite",
        )
        return any(hint in message for hint in drafting_hints)

    def _has_cover_image_intent(self, message: str) -> bool:
        lowered = message.lower()
        hints = (
            "配图",
            "封面",
            "封面图",
            "插图",
            "生成图片",
            "生成封面",
            "cover",
            "image",
            "illustration",
        )
        return any(hint in lowered for hint in hints)

    def _normalize_draft_image_value(self, value: Any) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            return None
        candidate = value.strip()
        if not candidate:
            return None
        if candidate.startswith("/uploads/"):
            return candidate
        if candidate.startswith("http://") or candidate.startswith("https://"):
            return candidate
        if candidate.startswith("data:image/"):
            return candidate
        return None

    async def _generate_material_draft(self, ctx: TurnContext) -> TurnResult:
        categories = await get_categories(ctx.db, skip=0, limit=200)
        current_draft_payload = ctx.current_draft.model_dump(mode="json", by_alias=True) if ctx.current_draft else None
        draft_result = await self.llm_provider.generate_news_draft(
            user_message=ctx.clean_message,
            current_draft=current_draft_payload,
            categories=categories,
            multimodal_context=ctx.multimodal_context,
        )

        normalized_image = self._normalize_draft_image_value(draft_result.get("image"))
        draft_result["image"] = normalized_image

        replace = bool(draft_result.get("replace", ctx.current_draft is None))
        patch = {
            key: draft_result.get(key)
            for key in ("title", "description", "content", "image", "categoryId", "sourceMode")
            if key in draft_result and (replace or draft_result.get(key) is not None)
        }
        updated_draft = await self.agent_draft_service.update_current_draft(
            current_user=ctx.current_user,
            session_id=ctx.session_id,
            patch=patch,
            replace=replace,
        )

        reply = draft_result.get("reply") or "我已经根据上传材料生成了当前新闻草稿。"
        if self._has_cover_image_intent(ctx.clean_message):
            generated = await self.cover_image_service.generate_for_draft(
                draft=updated_draft.model_dump(mode="json", by_alias=True)
            )
            updated_draft = await self.agent_draft_service.update_current_draft(
                current_user=ctx.current_user,
                session_id=ctx.session_id,
                patch={"image": generated["url"]},
                replace=False,
            )
            reply = "我已经根据上传材料生成了新闻草稿，并为草稿生成了封面图。"

        return TurnResult(
            reply=reply,
            intent="material_draft_generation",
            requires_confirmation=False,
            pending_action=None,
            draft=updated_draft,
            draft_updated=True,
            tool_debug_records=[],
            steps=1,
        )

    def _should_generate_cover_image(self, ctx: TurnContext) -> bool:
        if not ctx.current_user or not ctx.current_draft:
            return False
        return self._has_cover_image_intent(ctx.clean_message)

    async def _generate_cover_image_for_current_draft(self, ctx: TurnContext) -> TurnResult:
        if not ctx.current_draft:
            return TurnResult(
                reply="当前没有可用于生成配图的草稿，请先生成或整理一篇新闻草稿。",
                intent="cover_image_no_draft",
                draft=None,
                draft_updated=False,
                steps=1,
            )

        draft_payload = ctx.current_draft.model_dump(mode="json", by_alias=True)
        if not (draft_payload.get("title") or "").strip():
            return TurnResult(
                reply="当前草稿缺少标题，暂时无法生成封面图。请先完善草稿标题。",
                intent="cover_image_missing_title",
                draft=ctx.current_draft,
                draft_updated=False,
                steps=1,
            )

        generated = await self.cover_image_service.generate_for_draft(draft=draft_payload)
        updated_draft = await self.agent_draft_service.update_current_draft(
            current_user=ctx.current_user,
            session_id=ctx.session_id,
            patch={"image": generated["url"]},
            replace=False,
        )
        return TurnResult(
            reply="我已经根据当前草稿生成了封面图，并更新到草稿中。",
            intent="cover_image_generation",
            draft=updated_draft,
            draft_updated=True,
            steps=1,
        )

    async def _run_react_fallback(self, ctx: TurnContext) -> TurnResult:
        """Run ReAct runtime and handle confirmation rebuild."""
        if self._should_generate_cover_image(ctx):
            return await self._generate_cover_image_for_current_draft(ctx)
        if self._should_generate_draft_from_materials(ctx):
            return await self._generate_material_draft(ctx)

        memory_result = await self.agent_memory_manager.build_memory_context(
            session_store=ctx.session_store,
            session_id=ctx.session_id,
            messages=ctx.history_before,
            db=ctx.db,
            current_user=ctx.current_user,
        )
        react_runtime = ReActRuntime(llm_provider=self.llm_provider, tool_registry=ctx.tool_registry)
        run_result = await react_runtime.run(
            user_message=ctx.clean_message,
            context_messages=ctx.history_before,
            memory_context=memory_result["memory_context"] or None,
            multimodal_context=ctx.multimodal_context,
            run_id=ctx.run_id,
            session_id=ctx.session_id,
            user_id=ctx.user_id,
            message_preview=ctx.clean_message[:200],
        )

        run_result, pending_action, draft_updated = await self._process_react_confirmation(ctx, run_result)

        # Detect draft mutations from tool calls (draft.update / draft.clear)
        if not draft_updated:
            draft_updated = any(
                rec["toolName"] in ("draft.update", "draft.clear") and rec.get("success")
                for rec in run_result.tool_debug_records
            )

        draft_payload = None
        if ctx.current_user:
            draft_payload = await self.agent_draft_service.get_current_draft(
                current_user=ctx.current_user, session_id=ctx.session_id,
            )

        return TurnResult(
            reply=run_result.reply,
            intent=run_result.intent,
            requires_confirmation=run_result.requires_confirmation,
            pending_action=pending_action,
            draft=draft_payload,
            draft_updated=draft_updated,
            tool_debug_records=run_result.tool_debug_records,
            steps=run_result.steps,
            session_summary_used=memory_result["session_summary_used"],
            user_profile_used=memory_result["user_profile_used"],
        )

    async def _maybe_run_complex_task(self, ctx: TurnContext) -> TurnResult | None:
        if self._should_generate_cover_image(ctx):
            return None
        if self._should_generate_draft_from_materials(ctx):
            return None
        if not self.complex_task_router.should_evaluate(ctx.clean_message):
            return None

        memory_result = await self.agent_memory_manager.build_memory_context(
            session_store=ctx.session_store,
            session_id=ctx.session_id,
            messages=ctx.history_before,
            db=ctx.db,
            current_user=ctx.current_user,
        )

        raw_plan = await self.task_planner.plan(
            user_message=ctx.clean_message,
            context_messages=ctx.history_before,
            memory_context=memory_result["memory_context"] or None,
        )
        if raw_plan.get("complexity") != "complex":
            fallback_plan = self.task_planner.build_fallback_plan(ctx.clean_message)
            if not fallback_plan:
                return None
            raw_plan = fallback_plan

        validation = self.plan_validator.validate(raw_plan)
        if not validation.valid:
            fallback_plan = self.task_planner.build_fallback_plan(ctx.clean_message)
            if fallback_plan and fallback_plan != raw_plan:
                validation = self.plan_validator.validate(fallback_plan)
                if validation.valid:
                    raw_plan = fallback_plan

        if not validation.valid:
            logger.warning(
                "complex_task_plan_invalid session_id=%s run_id=%s errors=%s",
                ctx.session_id,
                ctx.run_id,
                validation.errors,
            )
            return None

        plan = self.task_planner.normalize(raw_plan)
        orchestrator = TaskOrchestrator(
            llm_provider=self.llm_provider,
            db=ctx.db,
            current_user=ctx.current_user,
            session_id=ctx.session_id,
            run_id=ctx.run_id,
            user_message=ctx.clean_message,
            context_messages=ctx.history_before,
            memory_context=memory_result["memory_context"] or None,
        )
        result = await orchestrator.execute(plan)
        return TurnResult(
            reply=result.reply,
            intent="complex_task" if result.status == "succeeded" else "complex_task_failed",
            requires_confirmation=False,
            pending_action=None,
            draft=ctx.current_draft,
            draft_updated=False,
            tool_debug_records=[],
            steps=result.node_count,
            session_summary_used=memory_result["session_summary_used"],
            user_profile_used=memory_result["user_profile_used"],
        )

    # Public API: chat

    async def chat(
            self,
            session_id: str | None,
            message: str,
            current_user: User | None = None,
            attachments: list[Any] | None = None,
    ) -> AgentChatResponse:
        clean_message = message.strip()

        if current_user is None:
            return self.build_login_required_response(session_id)

        async with AsyncSessionLocal() as db:
            ctx = await self._prepare_turn(db, session_id, clean_message, current_user, attachments)
            result = await self._maybe_run_complex_task(ctx) or await self._run_react_fallback(ctx)
            return await self._finalize_turn_response(ctx, result)

    # Public API: chat_stream

    async def chat_stream(
            self,
            session_id: str | None,
            message: str,
            current_user: User | None = None,
            attachments: list[Any] | None = None,
    ):
        clean_message = message.strip()

        # Login guard
        if current_user is None:
            reply = ZH_LOGIN_REQUIRED
            sid = session_id or ""
            yield ("message_start", {"sessionId": sid})
            for i in range(0, len(reply), 8):
                yield ("message_chunk", {"delta": reply[i:i + 8]})
            yield ("message_end", {
                "code": 200,
                "message": "新闻智能助手回复成功",
                "data": self.build_login_required_response(sid),
            })
            return

        async with AsyncSessionLocal() as db:
            ctx = await self._prepare_turn(db, session_id, clean_message, current_user, attachments)

            complex_result = await self._maybe_run_complex_task(ctx)
            if complex_result is not None:
                yield ("message_start", {"sessionId": ctx.session_id})
                for i in range(0, len(complex_result.reply), 12):
                    yield ("message_chunk", {"delta": complex_result.reply[i:i + 12]})
                response = await self._finalize_turn_response(ctx, complex_result)
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": response,
                })
                return

            if self._should_generate_cover_image(ctx):
                cover_result = await self._generate_cover_image_for_current_draft(ctx)
                yield ("message_start", {"sessionId": ctx.session_id})
                for i in range(0, len(cover_result.reply), 12):
                    yield ("message_chunk", {"delta": cover_result.reply[i:i + 12]})
                response = await self._finalize_turn_response(ctx, cover_result)
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": response,
                })
                return

            if self._should_generate_draft_from_materials(ctx):
                material_result = await self._generate_material_draft(ctx)
                yield ("message_start", {"sessionId": ctx.session_id})
                for i in range(0, len(material_result.reply), 12):
                    yield ("message_chunk", {"delta": material_result.reply[i:i + 12]})
                response = await self._finalize_turn_response(ctx, material_result)
                yield ("message_end", {
                    "code": 200,
                    "message": "新闻智能助手回复成功",
                    "data": response,
                })
                return

            memory_result = await self.agent_memory_manager.build_memory_context(
                session_store=ctx.session_store,
                session_id=ctx.session_id,
                messages=ctx.history_before,
                db=ctx.db,
                current_user=ctx.current_user,
            )
            react_runtime = ReActRuntime(llm_provider=self.llm_provider, tool_registry=ctx.tool_registry)

            yield ("message_start", {"sessionId": ctx.session_id})

            all_reply = ""
            run_result = None
            async for event_type, payload in react_runtime.run_with_stream(
                user_message=ctx.clean_message,
                context_messages=ctx.history_before,
                memory_context=memory_result["memory_context"] or None,
                multimodal_context=ctx.multimodal_context,
                run_id=ctx.run_id,
                session_id=ctx.session_id,
                user_id=ctx.user_id,
                message_preview=ctx.clean_message[:200],
            ):
                if event_type == "delta":
                    all_reply += payload["content"]
                    yield ("message_chunk", {"delta": payload["content"]})
                elif event_type == "final_result":
                    run_result = payload

            if run_result is None:
                run_result = ReActRunResult(
                    reply=all_reply or "模型没有返回有效内容，请稍后重试。",
                    intent="chat",
                )

            # Process confirmation
            run_result, pending_action, draft_updated = await self._process_react_confirmation(ctx, run_result)

            # Detect draft mutations from tool calls (draft.update / draft.clear)
            if not draft_updated:
                draft_updated = any(
                    rec["toolName"] in ("draft.update", "draft.clear") and rec.get("success")
                    for rec in run_result.tool_debug_records
                )

            # Persist and finalize
            await ctx.session_store.append_message(ctx.session_id, role="assistant", content=run_result.reply)
            _final_messages, trimmed_messages = await self._finalize_turn(ctx.session_store, ctx.session_id)

            draft_payload = None
            if ctx.current_user:
                draft_payload = await self.agent_draft_service.get_current_draft(
                    current_user=ctx.current_user, session_id=ctx.session_id,
                )

            tool_debug_records = [
                AgentToolCallDebug(
                    toolName=item["toolName"],
                    success=item.get("success", False),
                    error=item.get("error"),
                )
                for item in run_result.tool_debug_records
            ]

            session_summary_used = memory_result["session_summary_used"]
            user_profile_used = memory_result["user_profile_used"]

        logger.info(
            "agent_chat_stream finish user_id=%s session_id=%s run_id=%s intent=%s requires_confirmation=%s",
            ctx.user_id, ctx.session_id, ctx.run_id, run_result.intent, run_result.requires_confirmation,
        )
        yield ("message_end", {
            "code": 200,
            "message": "新闻智能助手回复成功",
            "data": AgentChatResponse(
                sessionId=ctx.session_id,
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
                    sessionSummaryUsed=session_summary_used,
                    userProfileUsed=user_profile_used,
                ),
            ),
        })

