from datetime import datetime

from typing import Optional

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, func, update, or_
from sqlalchemy.ext.asyncio import AsyncSession

from cache.news_cache import (
    get_cache_categories,
    set_cache_categories,
    get_cache_news_list,
    set_cache_news_list,
    get_cache_all_news_list,
    set_cache_all_news_list,
    get_cache_news_search_suggest,
    set_cache_news_search_suggest,
    get_cache_news_search_list,
    set_cache_news_search_list,
)
from models.news import Category, News
from models.users import User
from schemas.base import NewsItemBase
from schemas.news import NewsCreateRequest, NewsUpdateRequest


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
        return cached_list

    stmt = (select(News)
            .where(News.category_id==category_id,News.is_deleted.is_(False))
            .order_by(News.publish_time.desc())
            .offset(skip)
            .limit(limit))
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
    stmt = select(func.count(News.id)).where(News.category_id==category_id,News.is_deleted.is_(False))
    result=await db.execute(stmt)
    return result.scalar_one()    #返回单个结果,如果结果为空则抛出异常

#按照id查询新闻
async def get_news_detail_byId(db:AsyncSession,news_id: int):
    #根据id查询结果
    stmt = select(News).where(News.id==news_id,News.is_deleted.is_(False))
    result=await db.execute(stmt)
    return result.scalar_one_or_none()


#更新浏览量
async def increase_news_views(db:AsyncSession,news_id: int):
    stmt = update(News).where(News.id==news_id,News.is_deleted.is_(False)).values(views=News.views+1)
    result= await db.execute(stmt)
    await db.commit()

    #更新-> 检查数据库是否真的命中了数据->命中了返回True
    return result.rowcount>0



#获取相关新闻
async def get_related_news(db:AsyncSession,news_id: int,category_id: int,limit:int=5):
    #根据当前新闻的分类,查询其他新闻,并按浏览量降序,发布时间降序排序,返回limit条
    stmt = select(News).where(
        News.id!=news_id,
        News.category_id==category_id,
        News.is_deleted.is_(False)
        ).order_by(News.views.desc(),News.publish_time.desc()
        ).limit(limit)
    result=await db.execute(stmt)
    # return result.scalars().all()        #返回全量结果
    #用列表推导式将结果转换为字典列表
    related_news=result.scalars().all()
    return [{
        "id": news_detail.id,
        "title": news_detail.title,
        "description": news_detail.description,
        "content": news_detail.content,
        "image": news_detail.image,
        "author": news_detail.author,
        "publish_time": news_detail.publish_time,
        "categoryId": news_detail.category_id,
        "views": news_detail.views,
    } for news_detail in related_news]


#获取搜索建议列表
async def get_news_search_suggest(db:AsyncSession,keyword:str,limit:int=10):
    #先尝试从缓存中获取搜索建议
    cached=await get_cache_news_search_suggest(keyword,limit)
    if cached is not None:
        return cached
    search_condition = or_(
        News.title.like(f'%{keyword}%'),
        News.content.like(f'%{keyword}%'),
        News.description.like(f'%{keyword}%')
    )
    stmt = select(News).where(search_condition,News.is_deleted.is_(False)).order_by(News.publish_time.desc()).limit(limit)

    result=await db.execute(stmt)
    rows=result.scalars().all()
    if rows:
        data = [
            NewsItemBase.model_validate(item).model_dump(mode="json", by_alias=False)
            for item in rows
        ]
        await set_cache_news_search_suggest(keyword, limit, data,expire=300)
        return data
    await set_cache_news_search_suggest(keyword, limit, [],expire=60)
    return []



#获取全部搜索结果
async def get_news_search(
        db: AsyncSession,
        keyword: Optional[str],
        skip: int = 0,
        limit: int = 10,
        category_id: Optional[int] = None,
        sort: Optional[str] = "latest",
):
    page = skip // limit + 1
    normalized_keyword = (keyword or "").strip()
    cached = await get_cache_news_search_list(normalized_keyword, page, limit, category_id, sort or "latest")
    if cached is not None:
        return cached["list"], cached["total"]

    stmt = select(News).where(News.is_deleted.is_(False))
    total = select(func.count(News.id)).where(News.is_deleted.is_(False))

    if normalized_keyword:
        search_condition = or_(
            News.title.like(f'%{normalized_keyword}%'),
            News.content.like(f'%{normalized_keyword}%'),
            News.description.like(f'%{normalized_keyword}%')
        )
        stmt = stmt.where(search_condition)
        total = total.where(search_condition)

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

    data = [
        NewsItemBase.model_validate(item).model_dump(mode="json", by_alias=False)
        for item in result_list
    ]

    await set_cache_news_search_list(
        keyword=normalized_keyword,
        page=page,
        size=limit,
        category_id=category_id,
        sort=sort or "latest",
        data={
            "list": data,
            "total": total_count
        }
    )

    return data, total_count


#检查分类是否存在
async def category_exists(db:AsyncSession,category_id:int):
    stmt=select(Category.id).where(Category.id==category_id)
    result=await db.execute(stmt)
    return result.scalar_one_or_none() is not None


#清理文本,移除首尾空格,并返回None
def _clean_text(value:Optional[str]):
    if value is None:
        return None
    value=value.strip()
    return value or None

async def create_news_by_user(db:AsyncSession,user:User,news_data:NewsCreateRequest):
    if not await category_exists(db,news_data.category_id):
        raise HTTPException(status_code=400, detail="分类不存在")
    title=news_data.title.strip()
    content=news_data.content.strip()
    description=_clean_text(news_data.description)
    image=_clean_text(news_data.image)
    author=user.username or user.username

    news=News(
        title=title,
        content=content,
        description=description,
        image=image,
        author=author,
        category_id=news_data.category_id,
        publisher_user_id=user.id,
        views=0,
        publish_time=datetime.now(),
        is_deleted=False,
        deleted_at=None

    )
    db.add(news)
    await db.commit()
    await db.refresh(news)
    return news
async def get_user_news_list(
        db: AsyncSession,
        user_id: int,
        skip: int = 0,
        limit: int = 10,
        category_id: Optional[int] = None,
        keyword: Optional[str] = None,
):
    filters = [
        News.publisher_user_id == user_id,
        News.is_deleted.is_(False),
    ]

    if category_id is not None:
        filters.append(News.category_id == category_id)

    if keyword:
        filters.append(
            or_(
                News.title.like(f"%{keyword}%"),
                News.description.like(f"%{keyword}%"),
                News.content.like(f"%{keyword}%"),
            )
        )

    stmt = (
        select(News)
        .where(*filters)
        .order_by(News.publish_time.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(stmt)
    news_list = result.scalars().all()

    total_stmt = select(func.count(News.id)).where(*filters)
    total_result = await db.execute(total_stmt)
    total = total_result.scalar_one()

    return news_list, total


async def get_user_news_detail(db: AsyncSession, user_id: int, news_id: int):
    stmt = select(News).where(
        News.id == news_id,
        News.publisher_user_id == user_id,
        News.is_deleted.is_(False),
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def update_user_news(db: AsyncSession, user: User, news_id: int, news_data: NewsUpdateRequest):
    news_item = await get_user_news_detail(db, user.id, news_id)
    if not news_item:
        return None

    if not await category_exists(db, news_data.category_id):
        raise HTTPException(status_code=404, detail="新闻分类不存在")

    news_item.title = news_data.title.strip()
    news_item.description = _clean_text(news_data.description)
    news_item.content = news_data.content.strip()
    news_item.image = _clean_text(news_data.image)
    news_item.category_id = news_data.category_id
    news_item.author = user.nickname or user.username

    await db.commit()
    await db.refresh(news_item)
    return news_item


async def soft_delete_user_news(db: AsyncSession, user_id: int, news_id: int):
    stmt = (
        update(News)
        .where(
            News.id == news_id,
            News.publisher_user_id == user_id,
            News.is_deleted.is_(False),
        )
        .values(
            is_deleted=True,
            deleted_at=datetime.now(),
            updated_at=datetime.now(),
        )
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0


async def get_all_news_count(db: AsyncSession):
    stmt = select(func.count(News.id)).where(
        News.is_deleted.is_(False)
    )
    result = await db.execute(stmt)
    return result.scalar_one()

async def get_all_news_list(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 10,
        sort: str = "latest"
):
    page = skip // limit + 1
    cached_list = await get_cache_all_news_list(page, limit, sort)
    if cached_list:
        return cached_list

    stmt = select(News).where(
        News.is_deleted.is_(False)
    )

    if sort == "views":
        stmt = stmt.order_by(News.views.desc(), News.publish_time.desc())
    else:
        stmt = stmt.order_by(News.publish_time.desc())

    stmt = stmt.offset(skip).limit(limit)

    result = await db.execute(stmt)
    news_list = result.scalars().all()

    if news_list:
        news_data = [
            NewsItemBase.model_validate(item).model_dump(mode="json", by_alias=False)
            for item in news_list
        ]
        await set_cache_all_news_list(page, limit, sort, news_data)
        return news_data

    return []
