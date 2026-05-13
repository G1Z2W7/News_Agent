from uuid import uuid4

from config.db_conf import AsyncSessionLocal
from crud.agent_session import (
    count_agent_messages,
    create_agent_session,
    delete_user_agent_session,
    get_last_agent_message,
    list_user_agent_messages_by_public_id,
    list_user_agent_sessions,
)
from agent.schemas.session import (
    AgentSessionCreateResponse,
    AgentSessionItem,
    AgentSessionListResponse,
    AgentSessionMessageItem,
    AgentSessionMessagesResponse,
)


class AgentSessionService:
    async def create_session(
            self,
            user_id: int,
            title: str | None = None,
    ) -> AgentSessionCreateResponse:
        clean_title = (title or "").strip() or "新会话"
        clean_title = clean_title[:100]

        async with AsyncSessionLocal() as db:
            session_id = uuid4().hex
            session = await create_agent_session(
                db=db,
                session_id=session_id,
                user_id=user_id,
                title=clean_title,
            )

        return AgentSessionCreateResponse(
            sessionId=session.session_id,
            title=session.title,
        )

    async def list_sessions(
            self,
            user_id: int,
    ) -> AgentSessionListResponse:
        async with AsyncSessionLocal() as db:
            sessions = await list_user_agent_sessions(db, user_id)
            items: list[AgentSessionItem] = []

            for session in sessions:
                message_count = await count_agent_messages(db, session.id)
                last_message = await get_last_agent_message(db, session.id)
                last_preview = ""
                if last_message and last_message.content:
                    last_preview = last_message.content.strip()[:80]

                items.append(
                    AgentSessionItem(
                        sessionId=session.session_id,
                        title=session.title,
                        summary=session.summary or "",
                        updatedAt=session.updated_at,
                        createdAt=session.created_at,
                        messageCount=message_count,
                        lastMessagePreview=last_preview,
                    )
                )

        return AgentSessionListResponse(items=items)

    async def get_session_messages(
            self,
            user_id: int,
            session_id: str,
    ) -> AgentSessionMessagesResponse:
        async with AsyncSessionLocal() as db:
            session, messages = await list_user_agent_messages_by_public_id(
                db=db,
                user_id=user_id,
                session_id=session_id,
            )

        if not session:
            raise PermissionError("当前会话不存在或无权限访问")

        return AgentSessionMessagesResponse(
            sessionId=session.session_id,
            title=session.title,
            items=[
                AgentSessionMessageItem(
                    role=item.role,
                    content=item.content,
                    createdAt=item.created_at,
                )
                for item in messages
            ],
        )

    async def delete_session(
            self,
            user_id: int,
            session_id: str,
    ) -> bool:
        async with AsyncSessionLocal() as db:
            deleted = await delete_user_agent_session(
                db=db,
                user_id=user_id,
                session_id=session_id,
            )
        return deleted
