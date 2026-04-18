from datetime import datetime

from sqlalchemy import select, update, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from models.history import History
from models.news import News


#添加历史记录
#检查是否浏览过该新闻
async def add_news_history(
        db: AsyncSession,
        user_id: int,
        news_id: int
):
    query = select(History).where(History.user_id == user_id, History.news_id == news_id)
    result = await db.execute(query)
    # 是否有浏览记录
    is_history_news= result.scalar_one_or_none()
    if is_history_news:
        is_history_news.view_time=datetime.now()
        await db.commit()
        await db.refresh(is_history_news)
        return is_history_news
    else:
        history = History(user_id = user_id, news_id = news_id)
        db.add(history)
        await db.commit()
        await db.refresh(history)
        return history



#获取历史列表
async def get_history_list(
        db: AsyncSession,
        user_id: int,
        page:int,
        page_size:int
):
    count_query = select(func.count()).where(History.user_id == user_id)
    count_result=await db.execute(count_query)
    total=count_result.scalar_one()

    offset=(page-1)*page_size

    query = (select(News,History.view_time, History.id.label("history_id"))
             .join(History, News.id == History.news_id)
             .where(History.user_id == user_id)
             .order_by(History.view_time.desc())
             .offset(offset)
             .limit(page_size))

    result = await db.execute(query)
    rows = result.all()
    return rows, total

#删除单条历史记录
async def delete_history(
        db: AsyncSession,
        user_id: int,
        history_id: int
):
    stmt=delete(History).where(History.user_id == user_id, History.id == history_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0


async def delete_all_history(
        db: AsyncSession,
        user_id: int,
):
    stmt=delete(History).where(History.user_id == user_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0

