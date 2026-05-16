from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from crud.agent_session import (
    append_agent_message,
    bind_agent_session_user_if_needed,
    create_agent_session,
    get_agent_session_by_public_id,
    list_agent_messages,
    update_agent_session_summary,
)
from agent.runtime.session_store import BaseSessionStore


class DatabaseSessionStore(BaseSessionStore):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _load_session(self, session_id: str):
        return await get_agent_session_by_public_id(self.db, session_id)

    async def get_or_create_session(
            self,
            session_id: str | None,
            user_id: int | None = None,
    ) -> str:
        if session_id:
            session = await self._load_session(session_id)
            if session:
                if session.user_id is not None and user_id is not None and session.user_id != user_id:
                    raise PermissionError("当前会话不属于当前登录用户")
                await bind_agent_session_user_if_needed(self.db, session, user_id)
                return session.session_id

        new_session_id = uuid4().hex
        await create_agent_session(
            self.db,
            session_id=new_session_id,
            user_id=user_id,
            title="新会话",
        )
        return new_session_id

    async def get_messages(self, session_id: str) -> list[dict]:
        session = await self._load_session(session_id)
        if not session:
            return []

        rows = await list_agent_messages(self.db, session.id)
        return [
            {
                "role": row.role,
                "content": row.content,
            }
            for row in rows
        ]

    async def append_message(self, session_id: str, role: str, content: str):
        session = await self._load_session(session_id)
        if not session:
            raise ValueError("会话不存在，无法追加消息")
        await append_agent_message(
            self.db,
            agent_session_id=session.id,
            role=role,
            content=content,
        )

    async def replace_messages(self, session_id: str, messages: list[dict]):
        pass  # deprecated: messages are no longer deleted

    async def get_summarized_count(self, session_id: str) -> int:
        session = await self._load_session(session_id)
        return session.summarized_message_count if session else 0

    async def set_summarized_count(self, session_id: str, count: int):
        session = await self._load_session(session_id)
        if not session:
            raise ValueError("会话不存在，无法更新摘要计数")
        session.summarized_message_count = count
        from datetime import datetime
        session.updated_at = datetime.now()
        await self.db.commit()

    async def get_summary(self, session_id: str) -> str:
        session = await self._load_session(session_id)
        if not session:
            return ""
        return session.summary or ""

    async def set_summary(self, session_id: str, summary: str):
        session = await self._load_session(session_id)
        if not session:
            raise ValueError("会话不存在，无法更新摘要")
        await update_agent_session_summary(
            self.db,
            session=session,
            summary=summary,
        )
