from datetime import datetime
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_draft import AgentDraft


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None


async def get_agent_draft_by_session_id(
    db: AsyncSession,
    agent_session_id: int,
) -> AgentDraft | None:
    stmt = select(AgentDraft).where(AgentDraft.agent_session_id == agent_session_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_user_agent_draft_by_draft_id(
    db: AsyncSession,
    user_id: int,
    draft_id: str,
) -> AgentDraft | None:
    stmt = select(AgentDraft).where(
        AgentDraft.user_id == user_id,
        AgentDraft.draft_id == draft_id,
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def upsert_agent_draft(
    db: AsyncSession,
    user_id: int,
    agent_session_id: int,
    patch: dict,
    replace: bool = False,
) -> AgentDraft:
    draft = await get_agent_draft_by_session_id(db, agent_session_id)
    if not draft:
        draft = AgentDraft(
            draft_id=uuid4().hex,
            user_id=user_id,
            agent_session_id=agent_session_id,
            status="drafting",
            version=0,
        )
        db.add(draft)
        await db.flush()

    if replace:
        draft.title = None
        draft.description = None
        draft.content = None
        draft.image = None
        draft.category_id = None
        draft.source_news_id = None
        draft.source_news_title = None
        draft.source_mode = None

    if "title" in patch:
        draft.title = _clean_text(patch.get("title"))
    if "description" in patch:
        draft.description = _clean_text(patch.get("description"))
    if "content" in patch:
        draft.content = _clean_text(patch.get("content"))
    if "image" in patch:
        draft.image = _clean_text(patch.get("image"))
    if "categoryId" in patch:
        draft.category_id = patch.get("categoryId")
    if "sourceNewsId" in patch:
        draft.source_news_id = patch.get("sourceNewsId")
    if "sourceNewsTitle" in patch:
        draft.source_news_title = _clean_text(patch.get("sourceNewsTitle"))
    if "status" in patch and patch.get("status"):
        draft.status = patch["status"]
    else:
        draft.status = "drafting"
    if "sourceMode" in patch:
        draft.source_mode = _clean_text(patch.get("sourceMode"))

    draft.version = int(draft.version or 0) + 1
    draft.updated_at = datetime.now()

    await db.commit()
    await db.refresh(draft)
    return draft


async def set_agent_draft_status(
    db: AsyncSession,
    draft: AgentDraft,
    status: str,
) -> AgentDraft:
    draft.status = status
    draft.updated_at = datetime.now()
    await db.commit()
    await db.refresh(draft)
    return draft


async def clear_agent_draft(
    db: AsyncSession,
    agent_session_id: int,
) -> bool:
    stmt = delete(AgentDraft).where(AgentDraft.agent_session_id == agent_session_id)
    result = await db.execute(stmt)
    await db.commit()
    return bool(result.rowcount)
