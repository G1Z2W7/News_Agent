from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_action import AgentPendingAction
from models.agent_draft import AgentDraft
from models.agent_session import AgentSession, AgentMessage


def build_session_title_from_message(content: str, max_length: int = 30) -> str:
    text = (content or "").strip()
    if not text:
        return "新会话"
    if len(text) <= max_length:
        return text
    return text[:max_length].rstrip() + "..."


async def get_agent_session_by_public_id(
        db: AsyncSession,
        session_id: str,
) -> AgentSession | None:
    stmt = select(AgentSession).where(AgentSession.session_id == session_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_agent_session(
        db: AsyncSession,
        session_id: str,
        user_id: int | None = None,
        title: str = "新会话",
) -> AgentSession:
    session = AgentSession(
        session_id=session_id,
        user_id=user_id,
        title=title,
        summary="",
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def bind_agent_session_user_if_needed(
        db: AsyncSession,
        session: AgentSession,
        user_id: int | None,
) -> AgentSession:
    if session.user_id is None and user_id is not None:
        session.user_id = user_id
        await db.commit()
        await db.refresh(session)
    return session


async def touch_agent_session(
        db: AsyncSession,
        session: AgentSession,
) -> AgentSession:
    session.updated_at = datetime.now()
    await db.commit()
    await db.refresh(session)
    return session


async def update_agent_session_title_if_needed(
        db: AsyncSession,
        session: AgentSession,
        user_message: str,
) -> AgentSession:
    if not session.title or session.title == "新会话":
        session.title = build_session_title_from_message(user_message)
        session.updated_at = datetime.now()
        await db.commit()
        await db.refresh(session)
    return session


async def list_agent_messages(
        db: AsyncSession,
        agent_session_id: int,
) -> list[AgentMessage]:
    stmt = (
        select(AgentMessage)
        .where(AgentMessage.agent_session_id == agent_session_id)
        .order_by(AgentMessage.message_order.asc(), AgentMessage.id.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def append_agent_message(
        db: AsyncSession,
        agent_session_id: int,
        role: str,
        content: str,
) -> AgentMessage:
    existing_messages = await list_agent_messages(db, agent_session_id)
    next_order = len(existing_messages) + 1

    message = AgentMessage(
        agent_session_id=agent_session_id,
        role=role,
        content=content,
        message_order=next_order,
    )
    db.add(message)

    session_stmt = select(AgentSession).where(AgentSession.id == agent_session_id)
    session_result = await db.execute(session_stmt)
    session = session_result.scalar_one()
    session.updated_at = datetime.now()
    if role == "user" and (not session.title or session.title == "新会话"):
        session.title = build_session_title_from_message(content)

    await db.commit()
    await db.refresh(message)
    return message


async def replace_agent_messages(
        db: AsyncSession,
        agent_session_id: int,
        messages: list[dict],
) -> None:
    stmt = delete(AgentMessage).where(AgentMessage.agent_session_id == agent_session_id)
    await db.execute(stmt)

    for index, item in enumerate(messages, start=1):
        db.add(
            AgentMessage(
                agent_session_id=agent_session_id,
                role=item["role"],
                content=item["content"],
                message_order=index,
            )
        )

    session_stmt = select(AgentSession).where(AgentSession.id == agent_session_id)
    session_result = await db.execute(session_stmt)
    session = session_result.scalar_one()
    session.updated_at = datetime.now()

    await db.commit()


async def update_agent_session_summary(
        db: AsyncSession,
        session: AgentSession,
        summary: str,
) -> AgentSession:
    session.summary = summary
    session.updated_at = datetime.now()
    await db.commit()
    await db.refresh(session)
    return session


async def list_user_agent_sessions(
        db: AsyncSession,
        user_id: int,
) -> list[AgentSession]:
    stmt = (
        select(AgentSession)
        .where(AgentSession.user_id == user_id)
        .order_by(AgentSession.updated_at.desc(), AgentSession.id.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_user_agent_session_by_public_id(
        db: AsyncSession,
        user_id: int,
        session_id: str,
) -> AgentSession | None:
    stmt = (
        select(AgentSession)
        .where(
            AgentSession.user_id == user_id,
            AgentSession.session_id == session_id,
        )
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def list_user_agent_messages_by_public_id(
        db: AsyncSession,
        user_id: int,
        session_id: str,
) -> tuple[AgentSession | None, list[AgentMessage]]:
    session = await get_user_agent_session_by_public_id(db, user_id, session_id)
    if not session:
        return None, []
    messages = await list_agent_messages(db, session.id)
    return session, messages


async def delete_user_agent_session(
        db: AsyncSession,
        user_id: int,
        session_id: str,
) -> bool:
    session = await get_user_agent_session_by_public_id(db, user_id, session_id)
    if not session:
        return False

    await db.execute(
        delete(AgentPendingAction).where(AgentPendingAction.agent_session_id == session.id)
    )
    await db.execute(
        delete(AgentDraft).where(AgentDraft.agent_session_id == session.id)
    )
    await db.execute(
        delete(AgentMessage).where(AgentMessage.agent_session_id == session.id)
    )
    await db.execute(
        delete(AgentSession).where(AgentSession.id == session.id)
    )
    await db.commit()
    return True


async def count_agent_messages(
        db: AsyncSession,
        agent_session_id: int,
) -> int:
    stmt = select(func.count()).where(AgentMessage.agent_session_id == agent_session_id)
    result = await db.execute(stmt)
    return int(result.scalar_one() or 0)


async def get_last_agent_message(
        db: AsyncSession,
        agent_session_id: int,
) -> AgentMessage | None:
    stmt = (
        select(AgentMessage)
        .where(AgentMessage.agent_session_id == agent_session_id)
        .order_by(AgentMessage.message_order.desc(), AgentMessage.id.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()
