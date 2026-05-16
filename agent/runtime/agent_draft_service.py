import logging

from config.db_conf import AsyncSessionLocal
from crud.agent_action import expire_pending_actions_by_session_and_tool
from crud.agent_draft import (
    clear_agent_draft,
    get_agent_draft_by_session_id,
    get_user_agent_draft_by_draft_id,
    set_agent_draft_status,
    upsert_agent_draft,
)
from crud.agent_session import get_user_agent_session_by_public_id
from crud.news_cache import get_categories, get_user_news_detail
from agent.schemas.draft import AgentDraftPayload, AgentDraftResponse


logger = logging.getLogger(__name__)


class AgentDraftService:
    async def get_current_draft(
            self,
            current_user,
            session_id: str,
    ) -> AgentDraftPayload | None:
        async with AsyncSessionLocal() as db:
            session = await get_user_agent_session_by_public_id(
                db=db,
                user_id=current_user.id,
                session_id=session_id,
            )
            if not session:
                raise PermissionError("当前会话不存在或无权访问")

            draft = await get_agent_draft_by_session_id(db, session.id)
            if not draft:
                return None

            return await self._build_payload(db, draft)

    async def get_current_draft_response(
            self,
            current_user,
            session_id: str,
    ) -> AgentDraftResponse:
        draft = await self.get_current_draft(current_user, session_id)
        return AgentDraftResponse(
            sessionId=session_id,
            draft=draft,
        )

    async def update_current_draft(
            self,
            current_user,
            session_id: str,
            patch: dict,
            replace: bool = False,
    ) -> AgentDraftPayload:
        async with AsyncSessionLocal() as db:
            session = await get_user_agent_session_by_public_id(
                db=db,
                user_id=current_user.id,
                session_id=session_id,
            )
            if not session:
                raise PermissionError("当前会话不存在或无权访问")

            normalized_patch = dict(patch)
            if normalized_patch.get("categoryId") is not None:
                normalized_patch["categoryId"] = int(normalized_patch["categoryId"])
            if normalized_patch.get("sourceNewsId") is not None:
                normalized_patch["sourceNewsId"] = int(normalized_patch["sourceNewsId"])

            draft = await upsert_agent_draft(
                db=db,
                user_id=current_user.id,
                agent_session_id=session.id,
                patch=normalized_patch,
                replace=replace,
            )
            logger.info(
                "draft_updated user_id=%d session_id=%s draft_id=%s replace=%s fields=%s",
                current_user.id, session_id, draft.draft_id, replace, list(normalized_patch.keys()),
            )
            await self._expire_confirm_actions(db, session.id)
            return await self._build_payload(db, draft)

    async def load_published_news_as_current_draft(
            self,
            current_user,
            session_id: str,
            news_id: int,
    ) -> AgentDraftPayload:
        async with AsyncSessionLocal() as db:
            session = await get_user_agent_session_by_public_id(
                db=db,
                user_id=current_user.id,
                session_id=session_id,
            )
            if not session:
                raise PermissionError("当前会话不存在或无权访问")

            news_item = await get_user_news_detail(db, current_user.id, news_id)
            if not news_item:
                raise ValueError("published news not found")

            draft = await upsert_agent_draft(
                db=db,
                user_id=current_user.id,
                agent_session_id=session.id,
                patch={
                    "title": news_item.title,
                    "description": news_item.description,
                    "content": news_item.content,
                    "image": news_item.image,
                    "categoryId": news_item.category_id,
                    "sourceNewsId": news_item.id,
                    "sourceNewsTitle": news_item.title,
                    "sourceMode": "rewrite_existing",
                },
                replace=True,
            )
            logger.info(
                "draft_load_published user_id=%d session_id=%s news_id=%d draft_id=%s",
                current_user.id, session_id, news_id, draft.draft_id,
            )
            await self._expire_confirm_actions(db, session.id)
            return await self._build_payload(db, draft)

    async def clear_current_draft(
            self,
            current_user,
            session_id: str,
    ) -> bool:
        async with AsyncSessionLocal() as db:
            session = await get_user_agent_session_by_public_id(
                db=db,
                user_id=current_user.id,
                session_id=session_id,
            )
            if not session:
                raise PermissionError("当前会话不存在或无权访问")

            deleted = await clear_agent_draft(db, session.id)
            logger.info(
                "draft_cleared user_id=%d session_id=%s deleted=%s",
                current_user.id, session_id, deleted,
            )
            await self._expire_confirm_actions(db, session.id)
            return deleted

    async def get_user_draft_by_draft_id(
            self,
            current_user,
            draft_id: str,
    ):
        async with AsyncSessionLocal() as db:
            return await get_user_agent_draft_by_draft_id(
                db=db,
                user_id=current_user.id,
                draft_id=draft_id,
            )

    async def mark_draft_pending_publish(
            self,
            current_user,
            session_id: str,
    ) -> AgentDraftPayload:
        async with AsyncSessionLocal() as db:
            session = await get_user_agent_session_by_public_id(
                db=db,
                user_id=current_user.id,
                session_id=session_id,
            )
            if not session:
                raise PermissionError("当前会话不存在或无权访问")

            draft = await get_agent_draft_by_session_id(db, session.id)
            if not draft:
                raise ValueError("draft not found")

            draft = await set_agent_draft_status(db, draft, "pending_publish")
            logger.info(
                "draft_mark_pending_publish user_id=%d session_id=%s draft_id=%s",
                current_user.id, session_id, draft.draft_id,
            )
            return await self._build_payload(db, draft)

    async def mark_draft_published_by_draft_id(
            self,
            current_user,
            draft_id: str,
            source_news_id: int | None = None,
            source_news_title: str | None = None,
    ) -> AgentDraftPayload | None:
        async with AsyncSessionLocal() as db:
            draft = await get_user_agent_draft_by_draft_id(
                db=db,
                user_id=current_user.id,
                draft_id=draft_id,
            )
            if not draft:
                return None

            if source_news_id is not None:
                draft.source_news_id = source_news_id
            if source_news_title:
                draft.source_news_title = source_news_title
            draft = await set_agent_draft_status(db, draft, "published")
            return await self._build_payload(db, draft)

    async def _expire_confirm_actions(self, db, agent_session_id: int) -> None:
        for tool_name in ("news.publish", "news.update_my_news", "news.delete_my_news"):
            await expire_pending_actions_by_session_and_tool(
                db=db,
                agent_session_id=agent_session_id,
                tool_name=tool_name,
            )

    async def _build_payload(self, db, draft) -> AgentDraftPayload:
        categories = await get_categories(db, skip=0, limit=200)
        category_name = None
        if draft.category_id is not None:
            for item in categories or []:
                if int(item.get("id")) == int(draft.category_id):
                    category_name = item.get("name")
                    break

        missing_fields: list[str] = []
        if not (draft.title or "").strip():
            missing_fields.append("title")
        if not (draft.content or "").strip():
            missing_fields.append("content")
        if draft.category_id is None:
            missing_fields.append("categoryId")

        return AgentDraftPayload(
            draftId=draft.draft_id,
            version=int(draft.version or 0),
            title=draft.title,
            description=draft.description,
            content=draft.content,
            image=draft.image,
            categoryId=draft.category_id,
            categoryName=category_name,
            sourceNewsId=draft.source_news_id,
            sourceNewsTitle=draft.source_news_title,
            status=draft.status,
            sourceMode=draft.source_mode,
            missingFields=missing_fields,
            updatedAt=draft.updated_at,
        )
