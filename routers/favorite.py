import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud import favorite
from models.users import User
from mq.producer import publish_favorite_created_event
from schemas.favorite import FavoriteAddRequest, FavoriteCheckResponse, FavoriteListResponse
from utils.auth import get_current_user
from utils.response import success_response

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/favorite", tags=["favorite"])


@router.get("/check")
async def check_favorite(
    news_id: int = Query(..., alias="newsId"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    is_favorite = await favorite.is_news_favorite(db, user.id, news_id)
    return success_response(
        message="检查收藏成功",
        data=FavoriteCheckResponse(isFavorite=is_favorite),
    )


@router.post("/add")
async def add_favorite(
    data: FavoriteAddRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result, created = await favorite.add_news_favorite(db, user.id, data.news_id)

    if created:
        try:
            await publish_favorite_created_event(result)
        except Exception:
            logger.exception(
                "publish favorite mq event failed, favoriteId=%s, newsId=%s, userId=%s",
                result.id,
                result.news_id,
                user.id,
            )

    message = "添加收藏成功" if created else "已收藏，无需重复添加"
    return success_response(message=message, data=result)


@router.delete("/remove")
async def remove_favorite(
    news_id: int = Query(..., alias="newsId"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await favorite.remove_news_favorite(db, user.id, news_id)
    if not result:
        raise HTTPException(status_code=404, detail="收藏不存在")

    return success_response(message="取消收藏成功")


@router.get("/list")
async def get_favorite_list(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, alias="pageSize", ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await favorite.get_favorite_list(db, user.id, page, page_size)

    favorite_list = [
        {
            **news.__dict__,
            "favorite_time": favorite_time,
            "favorite_id": favorite_id,
        }
        for news, favorite_time, favorite_id in rows
    ]

    has_more = total > page * page_size
    data = FavoriteListResponse(
        list=favorite_list,
        total=total,
        has_more=has_more,
    )
    return success_response(message="获取收藏列表成功", data=data)


@router.delete("/clear")
async def clear_favorite(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await favorite.remove_all_favorite(db, user.id)
    return success_response(message=f"清除收藏成功，共删除{result}条收藏")
