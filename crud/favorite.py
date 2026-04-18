from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from models.favorite import Favorite
from models.news import News


# 检查用户是否收藏了新闻
async def is_nesws_favorite(db: AsyncSession, user_id: int, news_id: int):
    query = select(Favorite).where(
        Favorite.user_id == user_id,
        Favorite.news_id == news_id)
    result = await db.execute(query)
    #是否有收藏记录
    return result.scalar_one_or_none() is not None


# 添加收藏
async def add_news_favorite(db: AsyncSession, user_id: int, news_id: int):
    favorite = Favorite(user_id=user_id,news_id=news_id)
    db.add(favorite)
    await db.commit()
    await db.refresh(favorite)
    return favorite


#取消收藏
async def remove_news_favorite(db: AsyncSession, user_id: int, news_id: int):
    stmt = delete(Favorite).where(Favorite.user_id == user_id, Favorite.news_id == news_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0


# 获取收藏列表 获取的是某个用户的收藏列表+分页功能
async def get_favorite_list(
        db: AsyncSession,
        user_id: int,
        page:int =1,
        page_size:int=10
):
    #总量+收藏的新闻列表
    count_query = select(func.count()).where(Favorite.user_id == user_id)
    count_result= await db.execute(count_query)
    total = count_result.scalar_one()

    offset = (page - 1) * page_size

    #获取收藏列表 -> 联表查询 join() + 分页limit() + 收藏时间排序+ offset()
    # select(查询主体模型类,字段别名).join(联合查询的模型类，关联条件).where().order_by().offset().limit()
    #[
    #     (新闻对象，收藏时间，收藏id),
    #     (新闻对象，收藏时间，收藏id),
    # ]
    #
    query = (select(News,Favorite.created_at.label("favorite_time"),Favorite.id.label("favorite_id"))
             .join(Favorite,News.id == Favorite.news_id)
             .where(Favorite.user_id == user_id)
             .order_by(Favorite.created_at.desc())
             .offset(offset)
             .limit(page_size))

    result = await db.execute(query)
    rows=result.all()
    return rows, total


#清空当前用户的收藏列表
async def remove_all_favorite(
        db: AsyncSession,
        user_id: int
):
   stmt= delete(Favorite).where(Favorite.user_id == user_id)
   result = await db.execute(stmt)
   await db.commit()
   return result.rowcount or 0
