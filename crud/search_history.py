from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from models.search_history import SearchHistory
from models.users import User


async def get_search_history(db: AsyncSession, user_id: int, limit: int = 10):
    query=select(SearchHistory).where(SearchHistory.user_id == user_id).order_by(SearchHistory.last_search_time.desc()).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


async def create_search_history(db: AsyncSession, user_id: int, keyword: str,max_count: int = 20):
    keyword=keyword.strip()
    if len(keyword)<1:
        raise HTTPException(status_code=400,detail="搜索关键词不能为空")
    stmt=select(SearchHistory).where(SearchHistory.user_id == user_id,SearchHistory.keyword == keyword)
    result = await db.execute(stmt)
    history=result.scalar_one_or_none()
    if history:
        history.search_count+=1
        history.last_search_time=datetime.now()
        await db.commit()
        await db.refresh(history)
        return history

    new_history=SearchHistory(
        user_id=user_id,
        keyword=keyword,
        search_count=1,
        last_search_time=datetime.now(),
    )
    db.add(new_history)
    await db.commit()
    await db.refresh(new_history)
    await trim_search_history(db, user_id, max_count)

    return new_history



async def trim_search_history(db: AsyncSession, user_id: int, max_count: int = 20):
    stmt = (
        select(SearchHistory.id)
        .where(SearchHistory.user_id == user_id)
        .order_by(SearchHistory.last_search_time.desc())
        .offset(max_count)
    )

    result = await db.execute(stmt)
    ids = result.scalars().all()

    if not ids:
        return 0

    delete_stmt =delete(SearchHistory).where(SearchHistory.id.in_(ids))
    delete_result = await db.execute(delete_stmt)
    await db.commit()

    return delete_result.rowcount or 0


async def delete_search_history(
        db: AsyncSession,
        user_id: int,
        history_id: int
):
    stmt = delete(SearchHistory).where(
        SearchHistory.user_id == user_id,
        SearchHistory.id == history_id
    )

    result = await db.execute(stmt)
    await db.commit()

    return result.rowcount > 0


async def delete_all_search_history(
        db: AsyncSession,
        user_id: int
):
    stmt = delete(SearchHistory).where(SearchHistory.user_id ==
                                       user_id)

    result = await db.execute(stmt)
    await db.commit()

    return result.rowcount or 0