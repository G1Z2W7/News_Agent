from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from cache.news_cache import (
    clear_cache_news_list,
    clear_cache_all_news_list,
    clear_cache_news_search_suggest,
    clear_cache_news_search_list,
)
from config.db_conf import get_db
from crud import news_cache
from crud.news_cache import get_news_search_suggest
from models.users import User
from schemas.news import NewsListResponse, NewsDetailResponse, NewsSearchSuggestResponse, NewsCreateRequest, \
    UserNewsDetailResponse, NewsUpdateRequest
from utils.auth import get_current_user
from utils.response import success_response

#创建APIRouter实例(prefix : 路由前缀(API接口规范文档), tags : 标签)
router=APIRouter(prefix="/api/news",tags=["news"])


#接口实现流程
#1、模块化路由-> API接口规范文档
#2、定义模型类 -> 数据库表（数据库设计文档）
#3、在crud文件夹里面创建文件，封装操作数据库的方法
#4、在路由处理函数里面调用crud封装好的方法，响应结果

@router.get("/categories")
async def get_categories(skip: int = 0, limit: int = 100,db: AsyncSession = Depends(get_db)):

    categories=await news_cache.get_categories(db,skip,limit)
    # return {
    #     "code": 200,
    #     "message":"获取新闻分类成功",
    #     "data": categories
    # }
    return success_response(message="获取新闻分类成功",data=categories)


@router.get("/list")
async def get_news_list(
        category_id: int = Query(...,alias="categoryId"),
        page:int =1,
        page_size:int=Query(10,alias="pageSize",le=100),
        db: AsyncSession = Depends(get_db),

):
    #思路：根据分类ID，分页查询新闻列表，返回新闻列表、总条数、是否有更多
    offset = (page-1)*page_size
    news_list=await news_cache.get_news_list(db,category_id,offset,page_size)
    total=await news_cache.get_news_count(db,category_id)
    #跳过的+当前页数量<总条数,说明还有更多
    hasMore=offset+len(news_list)<total

    data=NewsListResponse(
        list=news_list,
        total=total,
        has_more=hasMore,
    )

    return success_response(message="获取新闻列表成功",data=data)

@router.get("/all")
async def get_all_news(
        page: int = Query(1, ge=1),
        page_size: int = Query(10, alias="pageSize", ge=1, le=100),
        sort: Optional[str] = Query("latest"),
        db: AsyncSession = Depends(get_db),
):
    if sort not in ("latest", "views"):
        raise HTTPException(status_code=400, detail="排序参数错误")

    offset = (page - 1) * page_size

    news_list = await news_cache.get_all_news_list(db, offset, page_size, sort)
    total = await news_cache.get_all_news_count(db)
    has_more = offset + len(news_list) < total

    data = NewsListResponse(
        list=news_list,
        total=total,
        has_more=has_more,
    )

    return success_response(message="获取全部新闻列表成功", data=data)

@router.get("/detail")
async def get_news_detail(
        news_id: int = Query(...,alias="id"),
        db: AsyncSession = Depends(get_db)):

    #思路：按id查询新闻，浏览量+1，获取相关新闻，响应结果
    news_detail=await news_cache.get_news_detail_byId(db,news_id)
    if not news_detail:
        raise HTTPException(status_code=404,detail="新闻不存在")

    #更新浏览量
    result=await news_cache.increase_news_views(db,news_detail.id)
    if not result:
        raise HTTPException(status_code=404,detail="新闻不存在")


    #获取相关新闻
    related_news=await news_cache.get_related_news(db,news_detail.id,news_detail.category_id)
    data = NewsDetailResponse(
        id=news_detail.id,
        title=news_detail.title,
        description=news_detail.description,
        content=news_detail.content,
        image=news_detail.image,
        author=news_detail.author,
        category_id=news_detail.category_id,
        views=news_detail.views,
        publish_time=news_detail.publish_time,
        related_news=related_news
    )

    return success_response(message="获取新闻详情成功",data=data)



@router.get("/search/suggest")
async def get_news_search(
        keyword:str=Query(...,min_length=1),
        limit:int=Query(10,ge=1,le=10),
        db: AsyncSession = Depends(get_db),
):
    keyword=keyword.strip()
    if len(keyword)<1:
        data=NewsSearchSuggestResponse(list=[])
        return success_response(message="获取新闻建议列表成功",data=data)

    result=await get_news_search_suggest(db,keyword,limit)
    data=NewsSearchSuggestResponse(list=result)

    return success_response(message="获取新闻建议列表成功",data=data)


@router.get("/search")
async def get_news_search(
        keyword:str=Query(...,min_length=1),
        page:int=Query(1,ge=1),
        page_size:int=Query(10,ge=1,le=100,alias="pageSize"),
        category_id:Optional[int]=Query(None,alias="categoryId"),
        sort:Optional[str]=Query("latest"),
        db: AsyncSession = Depends(get_db),
):
    keyword=keyword.strip()
    if sort not in("latest","views"):
        raise HTTPException(status_code=400,detail="排序参数错误")
    if len(keyword)<1:
        data=NewsListResponse(
            list=[],
            total=0,
            has_more=False,
        )
        return success_response(message="获取新闻搜索列表成功",data=data)
    offset = (page-1)*page_size
    result_list,total=await news_cache.get_news_search(db,keyword,offset,page_size,category_id,sort)
    has_more=offset+page_size<total
    data=NewsListResponse(
        list=result_list,
        total=total,
        has_more=has_more,
    )
    return success_response(message="获取新闻搜索列表成功",data=data)


@router.post("/publish")
async def publish_news(
        news_data: NewsCreateRequest,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
):
    created_news = await news_cache.create_news_by_user(db, user, news_data)
    await clear_cache_news_list()
    await clear_cache_all_news_list()
    await clear_cache_news_search_suggest()
    await clear_cache_news_search_list()

    data = UserNewsDetailResponse.model_validate(created_news)
    return success_response(message="发布新闻成功", data=data)

@router.get("/my/list")
async def get_my_news_list(
        page: int = Query(1, ge=1),
        page_size: int = Query(10, ge=1, le=100, alias="pageSize"),
        category_id: Optional[int] = Query(None, alias="categoryId"),
        keyword: Optional[str] = Query(None),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size
    keyword = keyword.strip() if keyword else None

    news_list, total = await news_cache.get_user_news_list(
        db=db,
        user_id=user.id,
        skip=offset,
        limit=page_size,
        category_id=category_id,
        keyword=keyword,
    )

    has_more = offset + len(news_list) < total
    data = NewsListResponse(
        list=news_list,
        total=total,
        has_more=has_more,
    )
    return success_response(message="获取本人发布新闻列表成功", data=data)


@router.get("/my/detail")
async def get_my_news_detail(
        news_id: int = Query(..., alias="id"),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
):
    news_item = await news_cache.get_user_news_detail(db, user.id, news_id)
    if not news_item:
        raise HTTPException(status_code=404, detail="新闻不存在或无权限查看")

    data = UserNewsDetailResponse.model_validate(news_item)
    return success_response(message="获取本人发布新闻详情成功", data=data)


@router.put("/updateMy/{news_id}")
async def update_my_news(
        news_id: int,
        news_data: NewsUpdateRequest,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
):
    updated_news = await news_cache.update_user_news(db, user, news_id, news_data)
    if not updated_news:
        raise HTTPException(status_code=404, detail="新闻不存在或无权限修改")

    await clear_cache_news_list()
    await clear_cache_all_news_list()
    await clear_cache_news_search_suggest()
    await clear_cache_news_search_list()
    data = UserNewsDetailResponse.model_validate(updated_news)
    return success_response(message="修改新闻成功", data=data)


@router.delete("/deleteMy/{news_id}")
async def delete_my_news(
        news_id: int,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
):
    result = await news_cache.soft_delete_user_news(db, user.id, news_id)
    if not result:
        raise HTTPException(status_code=404, detail="新闻不存在或无权限删除")

    await clear_cache_news_list()
    await clear_cache_all_news_list()
    await clear_cache_news_search_suggest()
    await clear_cache_news_search_list()
    return success_response(message="删除新闻成功")
