from json import JSONEncoder
from typing import Optional

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, func, update, or_
from sqlalchemy.ext.asyncio import AsyncSession

from cache.news_cache import get_cache_categories, set_cache_categories, get_cache_news_list, set_cache_news_list
from models.news import Category, News
from schemas.base import NewsItemBase


async def get_categories(db: AsyncSession,skip: int = 0, limit: int = 100):
    #先尝试从缓存中获取分类
    cached_categories = await get_cache_categories()
    if cached_categories:
        return cached_categories

    #如果缓存中没有,则从数据库中查询
    stmt = select(Category).offset(skip).limit(limit)
    result=await db.execute(stmt)
    categories= result.scalars().all()
    #写入缓存  categories是ORM对象列表,需要转换为字典列表
    if categories:
        categories = jsonable_encoder(categories)
        await set_cache_categories(categories)

    #返回数据
    return categories

#根据分类id获取新闻列表
async def get_news_list(db: AsyncSession,category_id: int,skip: int = 0, limit: int = 10):
    #先尝试从缓存中获取新闻列表
    page=skip//limit+1  #当前页码
    cached_list = await get_cache_news_list(category_id,page,limit)
    if cached_list:
        # return cached_news_list    #这是字典列表,需要转换为ORM对象列表
        return [News(**item) for item in cached_list]

    stmt = select(News).where(News.category_id==category_id).offset(skip).limit(limit)
    result=await db.execute(stmt)
    news_list= result.scalars().all()

    #写入缓存  news_list是ORM对象列表,需要转换为字典列表
    if news_list:
        #先把ORM数据转换成字典才能写入缓存
        #ORM转成Python,再转为字典
        #by_alias=False 表示不使用别名,直接使用字段名
        #model_dump(model="json",by_alias=False) 表示将字典转换为json字符串
        news_data = [NewsItemBase.model_validate(item).model_dump(mode="json",by_alias=False) for item in news_list]
        await set_cache_news_list(category_id,page,limit,news_data)

    #返回数据
    return news_list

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


#获取搜索建议列表
async def get_news_search_suggest(db:AsyncSession,keyword:str,limit:int=10):
    search_condition = or_(
        News.title.like(f'%{keyword}%'),
        News.content.like(f'%{keyword}%'),
        News.description.like(f'%{keyword}%')
    )
    stmt = select(News).where(search_condition).order_by(News.publish_time.desc()).limit(limit)

    result=await db.execute(stmt)
    return result.scalars().all()


#获取全部搜索结果
async def get_news_search(db:AsyncSession,keyword:str,skip:int=0,limit:int=10,category_id:Optional[int]=None,sort:Optional[str]="latest"):
    search_condition = or_(
        News.title.like(f'%{keyword}%'),
        News.content.like(f'%{keyword}%'),
        News.description.like(f'%{keyword}%')
    )
    stmt=select(News).where(search_condition)
    total = select(func.count(News.id)).where(search_condition)

    if category_id is not None:
        stmt=stmt.where(News.category_id==category_id)
        total=total.where(News.category_id==category_id)

    if sort is not None:

        if sort == "views":
            stmt=stmt.order_by(News.views.desc(),News.publish_time.desc())
        else:
            stmt=stmt.order_by(News.publish_time.desc())

    stmt=stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)

    result_list= result.scalars().all()

    total_result=await db.execute(total)
    total_count=total_result.scalar_one()


    return result_list,total_count

