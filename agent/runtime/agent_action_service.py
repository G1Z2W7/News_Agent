import json
import logging
from uuid import uuid4

from config.db_conf import AsyncSessionLocal
from crud.agent_action import (
    create_pending_action,
    get_user_pending_action,
    mark_action_cancelled,
    mark_action_executing,
    mark_action_executed,
    mark_action_failed,
)
from crud.agent_session import append_agent_message, get_user_agent_session_by_public_id
from agent.runtime.agent_draft_service import AgentDraftService
from agent.schemas.action import ActionDecisionResponse, PendingActionPayload
from agent.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class AgentActionService:
    def __init__(self):
        self.draft_service = AgentDraftService()

    async def create_pending_action(
            self,
            current_user,
            session_id: str,
            tool_name: str,
            arguments: dict,
            confirmation_message: str,
    ) -> PendingActionPayload:
        async with AsyncSessionLocal() as db:
            session = await get_user_agent_session_by_public_id(
                db=db,
                user_id=current_user.id,
                session_id=session_id,
            )
            if not session:
                raise PermissionError("当前会话不存在或无权访问")

            action = await create_pending_action(
                db=db,
                action_id=uuid4().hex,
                user_id=current_user.id,
                agent_session_id=session.id,
                tool_name=tool_name,
                arguments=arguments,
                confirmation_message=confirmation_message,
            )

        logger.info(
            "agent_action_create action_id=%s tool=%s user_id=%s session_id=%s",
            action.action_id,
            tool_name,
            current_user.id,
            session_id,
        )
        return PendingActionPayload(
            actionId=action.action_id,
            toolName=action.tool_name,
            arguments=arguments,
            confirmationMessage=action.confirmation_message,
            status=action.status,
        )

    async def confirm_action(
            self,
            current_user,
            action_id: str,
    ) -> ActionDecisionResponse:
        async with AsyncSessionLocal() as db:
            action = await get_user_pending_action(
                db=db,
                user_id=current_user.id,
                action_id=action_id,
            )
            if not action:
                raise PermissionError("当前动作不存在或无权访问")
            if action.status != "pending":
                raise ValueError("当前动作不是待确认状态，不能重复确认")

            await mark_action_executing(db, action)

            tool_registry = ToolRegistry(
                db=db,
                current_user=current_user,
            )
            tool = tool_registry.get_tool(action.tool_name)
            if not tool:
                raise ValueError(f"未找到动作对应工具：{action.tool_name}")

            arguments = json.loads(action.arguments_json or "{}")
            logger.info(
                "agent_action_confirm start action_id=%s tool=%s user_id=%s",
                action_id,
                action.tool_name,
                current_user.id,
            )
            try:
                result = await tool.execute(arguments)
                await mark_action_executed(db, action, result if isinstance(result, dict) else {"result": result})

                if action.tool_name in {"news.publish", "news.update_my_news"}:
                    draft_id = (arguments.get("draftId") or "").strip()
                    if draft_id:
                        news_id = result.get("newsId") if isinstance(result, dict) else None
                        news_title = result.get("title") if isinstance(result, dict) else None
                        await self.draft_service.mark_draft_published_by_draft_id(
                            current_user=current_user,
                            draft_id=draft_id,
                            source_news_id=news_id,
                            source_news_title=news_title,
                        )

                reply = self._build_success_reply(action.tool_name, result if isinstance(result, dict) else {})
                await append_agent_message(
                    db=db,
                    agent_session_id=action.agent_session_id,
                    role="assistant",
                    content=reply,
                )
                logger.info(
                    "agent_action_confirm success action_id=%s tool=%s user_id=%s",
                    action_id,
                    action.tool_name,
                    current_user.id,
                )
                return ActionDecisionResponse(
                    success=True,
                    actionId=action_id,
                    status="executed",
                    reply=reply,
                    error=None,
                )
            except Exception as exc:
                error_message = str(exc)
                await mark_action_failed(db, action, error_message)
                reply = self._build_failed_reply(action.tool_name, error_message)
                await append_agent_message(
                    db=db,
                    agent_session_id=action.agent_session_id,
                    role="assistant",
                    content=reply,
                )
                logger.warning(
                    "agent_action_confirm failed action_id=%s tool=%s user_id=%s error=%s",
                    action_id,
                    action.tool_name,
                    current_user.id,
                    error_message,
                )
                return ActionDecisionResponse(
                    success=False,
                    actionId=action_id,
                    status="failed",
                    reply=reply,
                    error=error_message,
                )

    async def cancel_action(
            self,
            current_user,
            action_id: str,
    ) -> ActionDecisionResponse:
        async with AsyncSessionLocal() as db:
            action = await get_user_pending_action(
                db=db,
                user_id=current_user.id,
                action_id=action_id,
            )
            if not action:
                raise PermissionError("当前动作不存在或无权访问")
            if action.status != "pending":
                raise ValueError("当前动作不是待确认状态，不能取消")

            await mark_action_cancelled(db, action)
            logger.info(
                "agent_action_cancel action_id=%s tool=%s user_id=%s",
                action_id,
                action.tool_name,
                current_user.id,
            )
            reply = "已取消本次操作。"
            await append_agent_message(
                db=db,
                agent_session_id=action.agent_session_id,
                role="assistant",
                content=reply,
            )

        return ActionDecisionResponse(
            success=True,
            actionId=action_id,
            status="cancelled",
            reply=reply,
        )

    def _build_success_reply(self, tool_name: str, result: dict) -> str:
        if tool_name == "favorite.add":
            if result.get("created"):
                return "已为你完成收藏。"
            return "这条新闻已经在你的收藏列表里。"
        if tool_name == "favorite.remove":
            if result.get("deleted"):
                return "已为你取消收藏。"
            return "这条新闻原本就不在你的收藏列表中。"
        if tool_name == "history.clear":
            return f"已为你清空浏览历史，共处理 {result.get('deletedCount', 0)} 条记录。"
        if tool_name == "news.publish":
            return f"已为你发布新闻《{result.get('title', '')}》。"
        if tool_name == "news.update_my_news":
            return f"已为你更新新闻《{result.get('title', '')}》。"
        if tool_name == "news.delete_my_news":
            return f"已为你删除新闻《{result.get('title', '')}》。"
        return "操作已执行完成。"

    def _build_failed_reply(self, tool_name: str, error_message: str) -> str:
        if tool_name == "news.publish":
            return f"这次发布没有成功：{error_message}"
        if tool_name == "news.update_my_news":
            return f"这次更新没有成功：{error_message}"
        if tool_name == "news.delete_my_news":
            return f"这次删除没有成功：{error_message}"
        return f"这次操作没有成功：{error_message}"
