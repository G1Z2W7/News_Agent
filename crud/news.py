from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.news import Category, News


async def get_categories(db: AsyncSession,skip: int = 0, limit: int = 100):
    stmt = select(Category).offset(skip).limit(limit)
    result=await db.execute(stmt)
    return result.scalars().all()

#根据分类id获取新闻列表
async def get_news_list(db: AsyncSession,category_id: int,skip: int = 0, limit: int = 10):
    stmt = select(News).where(News.category_id==category_id).offset(skip).limit(limit)
    result=await db.execute(stmt)
    return result.scalars().all()

#查询指定id分类下的新闻数量
async def get_news_count(db:AsyncSession,category_id: int):
    stmt = select(func.count(News.id)).where(News.category_id==category_id)
    result=await db.execute(stmt)
    return result.scalar_one()    #返回单个结果,如果结果为空则抛出异常

#按照id查询新闻
async def get_news_detail_byId(db:AsyncSession,news_id: int):
    #根据id查询结果
    stmt = select(News).where(News.id==news_id)
    result=await db.execute(stmt)
    return result.scalar_one_or_none()


#更新浏览量
async def increase_news_views(db:AsyncSession,news_id: int):
    stmt = update(News).where(News.id==news_id).values(views=News.views+1)
    result= await db.execute(stmt)
    await db.commit()

    #更新-> 检查数据库是否真的命中了数据->命中了返回True
    return result.rowcount>0



#获取相关新闻
async def get_related_news(db:AsyncSession,news_id: int,category_id: int,limit:int=5):
    #根据当前新闻的分类,查询其他新闻,并按浏览量降序,发布时间降序排序,返回limit条
    stmt = select(News).where(
        News.id!=news_id,
        News.category_id==category_id
        ).order_by(News.views.desc(),News.publish_time.desc()
        ).limit(limit)
    result=await db.execute(stmt)
    # return result.scalars().all()        #返回全量结果
    #用列表推导式将结果转换为字典列表
    related_news=result.scalars().all()
    return [{
        "id": news_detail.id,
        "title": news_detail.title,
        "content": news_detail.content,
        "image": news_detail.image,
        "author": news_detail.author,
        "publish_time": news_detail.publish_time,
        "categoryId": news_detail.category_id,
        "views": news_detail.views,
    } for news_detail in related_news]


