from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud import news
#创建APIRouter实例(prefix : 路由前缀(API接口规范文档), tags : 标签)
router=APIRouter(prefix="/api/news",tags=["news"])


#接口实现流程
#1、模块化路由-> API接口规范文档
#2、定义模型类 -> 数据库表（数据库设计文档）
#3、在crud文件夹里面创建文件，封装操作数据库的方法
#4、在路由处理函数里面调用crud封装好的方法，响应结果

@router.get("/categories")
async def get_categories(skip: int = 0, limit: int = 100,db: AsyncSession = Depends(get_db)):

    categories=await news.get_categories(db,skip,limit)
    return {
        "code": 200,
        "message":"获取新闻分类成功",
        "data": categories
    }


@router.get("/list")
async def get_news_list(
        category_id: int = Query(...,alias="categoryId"),
        page:int =1,
        page_size:int=Query(10,alias="pageSize",le=100),
        db: AsyncSession = Depends(get_db),

):
    #思路：根据分类ID，分页查询新闻列表，返回新闻列表、总条数、是否有更多
    offset = (page-1)*page_size
    news_list=await news.get_news_list(db,category_id,offset,page_size)
    total=await news.get_news_count(db,category_id)
    #跳过的+当前页数量<总条数,说明还有更多
    hasMore=offset+len(news_list)<total

    return {
        "code": 200,
        "message":"获取新闻列表成功",
        "data": {
            "list":news_list,
            "total":total,
            "hasMore":hasMore,
        }
    }


@router.get("/detail")
async def get_news_detail(
        news_id: int = Query(...,alias="id"),
        db: AsyncSession = Depends(get_db)):

    #思路：按id查询新闻，浏览量+1，获取相关新闻，响应结果
    news_detail=await news.get_news_detail_byId(db,news_id)
    if not news_detail:
        raise HTTPException(status_code=404,detail="新闻不存在")

    #更新浏览量
    result=await news.increase_news_views(db,news_detail.id)
    if not result:
        raise HTTPException(status_code=404,detail="新闻不存在")


    #获取相关新闻
    related_news=await news.get_related_news(db,news_detail.id,news_detail.category_id)

    return {
        "code": 200,
        "message":"success",
        "data":{
            "id":news_detail.id,
            "title":news_detail.title,
            "content":news_detail.content,
            "image":news_detail.image,
            "author":news_detail.author,
            "publish_time":news_detail.publish_time,
            "categoryId":news_detail.category_id,
            "views":news_detail.views,
            "relatedNews":related_news
        }
    }
